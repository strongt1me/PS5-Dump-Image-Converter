using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.ExceptionServices;
using System.Threading;
using System.Threading.Tasks;
using LibProsperoPkg.PFS;
using LibProsperoPkg.PFS.Compression;
using LibProsperoPkg.PKG;
using LibProsperoPkg.Util;

namespace PkgTool;

// Random access into the inner PPR-PFS of a finalized fPKG without decoding the whole image.
//
// LibProsperoPkg's own ExtractInnerFiles first materializes the complete logical inner image
// (decrypt outer -> NAPS-decode everything to a temp file) and then walks it. For "list" and
// "extract a few members" that is the wrong cost model: a 100 GB game would be decoded twice
// to read a 1 MB directory tree. This class chains the library's public random-access pieces
// instead:
//
//   package file
//     -> plain SubStream, or ProsperoOuterPfsDecryptReader (AES-XTS per 64 KiB outer block)
//     -> PfsReader (outer)               (finds pfs_image.dat + naps_pkg_layout.dat)
//     -> NapsBlockReader                 (NAPS plan built once; Kraken/stored spans decoded on
//                                         demand through the library's DecodeSpan; LRU cache)
//     -> PfsReader (inner)               (the /app0 tree: names, sizes, offsets)
//
// Both outer layouts are handled: PlaintextNoAuth (mode 0x000D with the "PPPLAIN-NOAUTH!" seed
// marker — what this tool builds since 1.1.10, read straight from the file) and the encrypted
// one (mode 0x000D with a real seed, decrypted block by block). The library's own
// DecodePlaintextInnerPfsRange covers only the former.
internal sealed class InnerImage : IDisposable
{
    public const int OuterBlockSize = 65536;

    readonly FileStream _fs;
    readonly IMemoryReader _outerReader;
    readonly IMemoryReader _imageView;
    readonly StreamWrapper _pfsImage;
    readonly NapsLayoutDocument _layout;
    readonly ProsperoNapsPlan _plan;
    readonly NapsBlockReader _blocks;

    public string PackagePath { get; }
    public long LogicalSize => _plan.UncompressedSize;
    public long SuperblockOffset { get; }
    public PfsReader Pfs { get; }
    /// <summary>Number of DecompressRange calls made so far (diagnostics).</summary>
    public int RangeCalls => _blocks.RangeCalls;
    public long RangeBytes => _blocks.RangeBytes;
    public int ParallelCalls => _blocks.ParallelCalls;

    public InnerImage(string packagePath, string passcode, int cacheBlockSize = 1 << 20, int cacheBlocks = 32)
    {
        PackagePath = packagePath;
        _fs = File.OpenRead(packagePath);
        try
        {
            var pkg = ProsperoPkgReader.Read(_fs);
            var map = ProsperoPackageArchive.Inspect(_fs);
            if (pkg.Fih == null || map.OuterSuperblockIndex < 0)
                throw new InvalidDataException("package is not a finalized image (no FIH header) — it has no inner PFS to read.");
            var header = pkg.Header ?? throw new InvalidDataException("package has no CNT header.");
            if (map.OuterPfsSize <= 0 || map.OuterPfsSize % OuterBlockSize != 0)
                throw new InvalidDataException("outer PFS is empty or not 64 KiB aligned.");
            long blockCountL = map.OuterPfsSize / OuterBlockSize;
            if (blockCountL > int.MaxValue) throw new InvalidDataException("outer PFS block count exceeds Int32.");
            int blockCount = (int)blockCountL;

            // Outer superblock: mode + seed decide between plaintext/no-auth and encrypted layouts.
            var sb = new byte[OuterBlockSize];
            _fs.Position = map.OuterPfsOffset + (long)map.OuterSuperblockIndex * OuterBlockSize;
            _fs.ReadExactly(sb);
            ushort mode = BinaryPrimitives.ReadUInt16LittleEndian(sb.AsSpan(28, 2));
            const ushort ExpectedMode = 0x000D; // Signed | Encrypted | UnknownFlagAlwaysSet
            if (mode != ExpectedMode)
                throw new InvalidDataException($"unsupported outer PFS mode 0x{mode:X4}; expected 0x000D.");
            var icv = sb.AsSpan(896, 32);
            if (!ProsperoOuterPfsSignature.ComputeSuperblockIcv(sb).AsSpan().SequenceEqual(icv))
                throw new InvalidDataException("outer PFS superblock ICV mismatch — the package is damaged.");
            var seed = sb.AsSpan(880, 16).ToArray();

            if (seed.AsSpan().SequenceEqual(ProsperoOuterPfsBuilder.PlaintextNoAuthSeedMarker))
            {
                _outerReader = new LibProsperoPkg.Util.StreamReader(new SubStream(_fs, map.OuterPfsOffset, map.OuterPfsSize), 0);
            }
            else
            {
                var (tweakKey, dataKey) = ProsperoPfsKeys.DeriveImageEncryptionKeys(
                    ProsperoPfsKeys.DeriveEkpfs(header.ContentId, passcode), seed);
                int innerBlocks = checked((int)pkg.Fih.InnerImageBlockCount);
                if (innerBlocks > map.OuterSuperblockIndex)
                    throw new InvalidDataException("FIH inner-image block count crosses the outer superblock.");
                var kinds = new ProsperoOuterBlockKind[blockCount];
                Array.Fill(kinds, ProsperoOuterBlockKind.Signed);
                for (int i = 0; i < innerBlocks; i++) kinds[i] = ProsperoOuterBlockKind.Data;
                kinds[map.OuterSuperblockIndex] = ProsperoOuterBlockKind.Plaintext;
                _outerReader = new ProsperoOuterPfsDecryptReader(_fs, map.OuterPfsSize, tweakKey, dataKey, kinds,
                                                                 OuterBlockSize, map.OuterPfsOffset);
            }

            PfsReader outer;
            try
            {
                outer = new PfsReader(_outerReader, 0, null, null, null,
                                      (long)map.OuterSuperblockIndex * OuterBlockSize, encryptedDataAlreadyDecrypted: true);
            }
            catch (Exception ex)
            {
                throw new InvalidDataException("outer PFS did not parse (" + ex.Message + ") — wrong --passcode?", ex);
            }
            var imageFile = FindOuterFile(outer, "pfs_image.dat");
            var layoutFile = FindOuterFile(outer, ProsperoNapsLayout.FileName);
            _layout = ProsperoNapsLayout.Parse(layoutFile.ReadAllBytes());
            _plan = ProsperoNapsImage.BuildPlan(_layout);
            _imageView = imageFile.GetView();
            _pfsImage = new StreamWrapper(_imageView, imageFile.size);
            _blocks = new NapsBlockReader(_pfsImage, _layout, _plan, cacheBlockSize, cacheBlocks);

            SuperblockOffset = LocateInnerSuperblock();
            if (SuperblockOffset < 0)
                throw new InvalidDataException("the NAPS logical stream does not contain an inner PPR-PFS superblock.");
            Pfs = new PfsReader(_blocks, 0, null, null, null, SuperblockOffset, encryptedDataAlreadyDecrypted: true);
        }
        catch
        {
            Dispose();
            throw;
        }
    }

    static PfsReader.File FindOuterFile(PfsReader pfs, string name)
        => pfs.GetAllFiles().FirstOrDefault(f => string.Equals(Path.GetFileName(f.FullName), name, StringComparison.Ordinal))
           ?? throw new InvalidDataException("outer PFS does not contain " + name + ".");

    // The library scans the decoded image forward in 64 KiB steps and takes the first hit. Our
    // images are data-first, so that scan would decode everything. Try the cheap candidates
    // first (they cost one cache block each) and only fall back to the library's full scan.
    long LocateInnerSuperblock()
    {
        long total = _plan.UncompressedSize;
        var probe = new byte[12];
        bool Hit(long off)
        {
            if (off < 0 || off % OuterBlockSize != 0 || off + probe.Length > total) return false;
            _blocks.Read(off, probe, 0, probe.Length);
            return IsSuperblock(probe);
        }
        var tried = new HashSet<long>();
        bool Try(long off) => tried.Add(off) && Hit(off);

        // 1. Data-first layout: metadata is the last NAPS logical file, superblock at its start.
        foreach (var f in _plan.Files.Reverse().Take(8))
            if (Try(f.UncompressedOffset)) return f.UncompressedOffset;
        // 2. Metadata-first layout.
        if (Try(0)) return 0;
        // 3. Backwards from the end (bounded), then the library's forward scan as a last resort.
        long lastBlock = (total / OuterBlockSize - 1) * OuterBlockSize;
        long backLimit = Math.Max(0, lastBlock - 4096L * OuterBlockSize); // 256 MiB
        for (long off = lastBlock; off >= backLimit; off -= OuterBlockSize)
            if (Try(off)) return off;
        Console.Error.WriteLine("[warn] inner superblock not at a NAPS file boundary — falling back to a full forward scan.");
        for (long off = 0; off + OuterBlockSize <= total; off += OuterBlockSize)
            if (Try(off)) return off;
        return -1;
    }

    static bool IsSuperblock(ReadOnlySpan<byte> b)
        => BinaryPrimitives.ReadUInt64LittleEndian(b) == 2 && b[8] == 0x0B && b[9] == 0x2A && b[10] == 0x33 && b[11] == 0x01;

    /// <summary>Path of a node relative to the user root, forward slashes, no leading slash.</summary>
    public string RelativePath(PfsReader.Node node)
    {
        var uroot = Pfs.GetURoot();
        var parts = new List<string>();
        for (PfsReader.Node? n = node; n != null && !ReferenceEquals(n, uroot); n = n.parent)
            parts.Add(n.name);
        parts.Reverse();
        return string.Join('/', parts);
    }

    /// <summary>All directories below the user root (recursive), excluding the root itself.</summary>
    public IEnumerable<PfsReader.Dir> AllDirs()
    {
        var stack = new Stack<PfsReader.Dir>();
        stack.Push(Pfs.GetURoot());
        while (stack.Count > 0)
        {
            var d = stack.Pop();
            foreach (var c in d.children)
                if (c is PfsReader.Dir dd) { yield return dd; stack.Push(dd); }
        }
    }

    /// <summary>
    /// Writes the logical (decompressed) content of <paramref name="file"/> to <paramref name="dest"/>,
    /// exactly as the library's File.Save(path, decompress: true) would. Contiguous plain files
    /// (every file a PPR direct-offset image holds) take a chunked fast path (<see cref="CopyExtent"/>),
    /// 32 MiB at a time, so a large file never has to fit in RAM and the
    /// per-call overhead stays negligible; the 1 MiB LRU blocks are for metadata random access.
    /// </summary>
    public void CopyFile(PfsReader.File file, Stream dest, Action<long>? progress = null, int chunkSize = 32 << 20)
    {
        bool compressed = file.flags.HasFlag(InodeFlags.compressed);
        if (compressed || file.blocks != null)
        {
            // Library path (legacy zlib PFSC inode or a non-contiguous extent). Same code the
            // full extraction runs, just over the cached NAPS reader.
            file.CopyTo(dest, decompress: true);
            progress?.Invoke(file.size);
            return;
        }
        if (dest.CanSeek) dest.SetLength(file.size);
        long remaining = file.size, pos = file.offset;
        if (pos < 0 || pos + remaining > LogicalSize)
            throw new InvalidDataException($"file extent [0x{pos:X},+0x{remaining:X}) lies outside the logical image (0x{LogicalSize:X}).");
        CopyExtent(pos, remaining, dest, progress, chunkSize);
    }

    readonly byte[][] _copyBuffers = { Array.Empty<byte>(), Array.Empty<byte>() };

    /// <summary>
    /// Copies one plain extent of the logical image chunk by chunk. While one chunk is decoded (on several
    /// threads), the stored bytes of the next one are read and the previous one is written. Reads and writes each
    /// stay sequential and on one thread at a time, which a hard disk needs.
    /// </summary>
    void CopyExtent(long pos, long remaining, Stream dest, Action<long>? progress, int chunkSize)
    {
        if (remaining <= 0) return;
        int size = (int)Math.Min(remaining, chunkSize);
        var current = _blocks.Load(pos, size, 0);
        Task<NapsBlockReader.StoredRange?>? reading = null;
        Task? writing = null;
        int written = 0;                                   // bytes of the chunk `writing` writes
        void FinishWrite()
        {
            if (writing == null) return;
            var task = writing; writing = null;
            task.GetAwaiter().GetResult();
            progress?.Invoke(written);
        }
        try
        {
            for (int turn = 0; remaining > 0; turn ^= 1)
            {
                int n = (int)Math.Min(remaining, chunkSize), next = (int)Math.Min(remaining - n, chunkSize), other = turn ^ 1;
                long nextPos = pos + n;
                // Without preloaded bytes the decoder reads the package itself, so nothing may read beside it.
                if (next > 0 && current != null) reading = Task.Run(() => _blocks.Load(nextPos, next, other));
                if (_copyBuffers[turn].Length < n) _copyBuffers[turn] = new byte[size];
                var buffer = _copyBuffers[turn];
                _blocks.DecompressInto(pos, buffer, n, current);
                FinishWrite();                             // frees the other buffer for the next turn
                written = n;
                if (next > 0) writing = Task.Run(() => dest.Write(buffer, 0, n));
                else { dest.Write(buffer, 0, n); progress?.Invoke(n); }
                pos = nextPos; remaining -= n;
                if (next == 0) break;
                if (reading != null)
                {
                    var task = reading; reading = null;
                    current = task.GetAwaiter().GetResult();
                }
                else current = _blocks.Load(pos, next, other);
            }
        }
        finally
        {
            // A failed step must not leave a read or write running on a stream the caller closes next.
            foreach (var task in new Task?[] { reading, writing })
                if (task != null) { try { task.Wait(); } catch (AggregateException) { } }
        }
    }

    /// <summary>True when the file's data is one plain extent of the logical image: only such a file can be
    /// copied starting in the middle (<see cref="CopyFileFrom"/>). Compressed (legacy PFSC) and non-contiguous
    /// files have to be read from their first byte.</summary>
    public static bool IsContiguous(PfsReader.File file)
        => !file.flags.HasFlag(InodeFlags.compressed) && file.blocks == null;

    /// <summary>
    /// Like <see cref="CopyFile"/>, but starts at byte <paramref name="start"/> - to carry on an interrupted upload.
    /// Only a contiguous plain file can start in the middle; for any other file, and for a start outside
    /// 1..size-1, the whole file is copied. Returns the offset the copy really started at: the caller needs it to
    /// know whether it is appending or overwriting.
    /// (The idea is fpkg2ftp's CopyFileFrom, kvaps, GPL-3.0-or-later; rewritten here.)
    /// </summary>
    public long CopyFileFrom(PfsReader.File file, Stream dest, long start, Action<long>? progress = null, int chunkSize = 32 << 20)
    {
        if (start <= 0 || start >= file.size || !IsContiguous(file))
        {
            CopyFile(file, dest, progress, chunkSize);
            return 0;
        }
        long remaining = file.size - start, pos = file.offset + start;
        if (file.offset < 0 || file.offset + file.size > LogicalSize)
            throw new InvalidDataException($"file extent [0x{file.offset:X},+0x{file.size:X}) lies outside the logical image (0x{LogicalSize:X}).");
        CopyExtent(pos, remaining, dest, progress, chunkSize);
        return start;
    }

    public void Dispose()
    {
        _pfsImage?.Dispose();
        _imageView?.Dispose();
        _outerReader?.Dispose();
        _fs?.Dispose();
    }
}

/// <summary>
/// IMemoryReader over the NAPS-decoded logical inner image. Serves reads from an LRU cache of
/// aligned blocks; each miss decodes exactly the spans one block touches, so directory walks
/// touch a few hundred KiB of a multi-GB image.
///
/// The library's ProsperoNapsImage.DecompressRange rebuilds the whole NAPS plan on every call
/// and scans every span linearly (about 80 ms per call on a 100 GB image). Here the plan is
/// built once, the overlapping spans are found by binary search and decoded with the library's
/// own span decoder (its private DecodeSpan, bound once by reflection — the same code its
/// DecompressRange runs per span). If that method cannot be bound, the library path is used.
///
/// Spans are independent of each other and the decoder keeps no mutable state (checked in the IL of
/// LibProsperoPkg d7090eb6: DecodeSpan and the 68 methods below it store to no static field), so the spans of
/// one range are decoded in parallel once their stored bytes are in memory (<see cref="Load"/>).
/// </summary>
internal sealed class NapsBlockReader : IMemoryReader
{
    readonly Stream _pfsImage;
    readonly NapsLayoutDocument _layout;
    readonly ProsperoNapsPlan _plan;
    readonly long _total;
    readonly long _storedSize;          // of pfs_image.dat; asked once, the decoder threads must not touch the stream
    readonly int _blockSize;
    readonly int _capacity;
    readonly Dictionary<long, LinkedListNode<(long index, byte[] data)>> _map = new();
    readonly LinkedList<(long index, byte[] data)> _lru = new();

    static readonly Func<Stream, NapsLayoutDocument, ProsperoNapsSpan, byte[]>? s_decodeSpan = BindDecodeSpan();

    static Func<Stream, NapsLayoutDocument, ProsperoNapsSpan, byte[]>? BindDecodeSpan()
    {
        try
        {
            var m = typeof(ProsperoNapsImage).GetMethod("DecodeSpan", BindingFlags.NonPublic | BindingFlags.Static, null,
                                                        new[] { typeof(Stream), typeof(NapsLayoutDocument), typeof(ProsperoNapsSpan) }, null);
            if (m == null || m.ReturnType != typeof(byte[])) return null;
            return (Func<Stream, NapsLayoutDocument, ProsperoNapsSpan, byte[]>)Delegate.CreateDelegate(
                typeof(Func<Stream, NapsLayoutDocument, ProsperoNapsSpan, byte[]>), m);
        }
        catch { return null; }
    }

    /// <summary>True when spans are decoded through the bound DecodeSpan (diagnostics).</summary>
    public static bool UsesSpanDecoder => s_decodeSpan != null;

    public int RangeCalls { get; private set; }
    public long RangeBytes { get; private set; }
    /// <summary>How many of the calls decoded from preloaded bytes, on several threads (diagnostics).</summary>
    public int ParallelCalls { get; private set; }

    /// <summary>Decoder threads: half of the logical processors, 1 to 8, so the computer stays usable during a
    /// long extract. PKG_TOOL_THREADS overrides it (1 = one thread, as before).</summary>
    public static readonly int Threads = DecoderThreads();

    static int DecoderThreads()
        => int.TryParse(Environment.GetEnvironmentVariable("PKG_TOOL_THREADS"), out int n) && n > 0
            ? Math.Min(n, 64)
            : Math.Clamp(Environment.ProcessorCount / 2, 1, 8);

    public NapsBlockReader(Stream pfsImage, NapsLayoutDocument layout, ProsperoNapsPlan plan, int blockSize, int capacity)
    {
        if (blockSize <= 0 || (blockSize & (blockSize - 1)) != 0) throw new ArgumentOutOfRangeException(nameof(blockSize), "power of two required");
        _pfsImage = pfsImage; _layout = layout; _plan = plan; _total = plan.UncompressedSize; _storedSize = pfsImage.Length; _blockSize = blockSize; _capacity = Math.Max(1, capacity);
    }

    /// <summary>The stored (still compressed) bytes of the spans one logical range touches, one after the other.</summary>
    internal sealed class StoredRange
    {
        public required int First;             // index of the first span
        public required int[] Start;           // Start[i] = where span First + i begins in Data; one more entry for the end
        public required byte[] Data;
        public int Count => Start.Length - 1;
    }

    readonly byte[][] _stored = { Array.Empty<byte>(), Array.Empty<byte>() };

    /// <summary>
    /// Reads the stored bytes of the logical range into buffer <paramref name="slot"/> (0 or 1; valid until the next
    /// Load with the same slot), neighbouring spans in one read. Null when there is nothing to gain from it (one
    /// thread only, a single span) or when a span lies outside the package: the caller then decodes without it,
    /// and the decoder reports the damage.
    /// </summary>
    public StoredRange? Load(long offset, int length, int slot)
    {
        if (s_decodeSpan == null || Threads < 2 || offset < 0 || length <= 0 || offset + length > _total) return null;
        var spans = _plan.Spans;
        long end = offset + length, sum = 0;
        int first = FirstSpan(offset), count = 0;
        for (; first + count < spans.Count && spans[first + count].UncompressedOffset < end; count++)
        {
            var s = spans[first + count];
            if (s.StoredOffset < 0 || s.CompressedLength < 0 || s.StoredOffset > _storedSize - s.CompressedLength) return null;
            sum += s.CompressedLength;
        }
        if (count < 2 || sum > int.MaxValue / 2) return null;
        if (_stored[slot].Length < sum) _stored[slot] = new byte[sum + sum / 8];
        var data = _stored[slot];
        var start = new int[count + 1];
        for (int i = 0; i < count;)
        {
            long from = spans[first + i].StoredOffset, to = from;
            int at = start[i];
            for (; i < count && spans[first + i].StoredOffset == to; i++)
            {
                to += spans[first + i].CompressedLength;
                start[i + 1] = start[i] + spans[first + i].CompressedLength;
            }
            _pfsImage.Position = from;
            _pfsImage.ReadExactly(data, at, (int)(to - from));
        }
        return new StoredRange { First = first, Start = start, Data = data };
    }

    /// <summary>Decodes the logical range into the start of <paramref name="target"/>, from the bytes
    /// <see cref="Load"/> read for exactly this range, or from the package when there are none.</summary>
    public void DecompressInto(long offset, byte[] target, int length, StoredRange? stored)
    {
        if (stored == null)
        {
            Buffer.BlockCopy(DecompressRange(offset, length), 0, target, 0, length);
            return;
        }
        RangeCalls++; RangeBytes += length; ParallelCalls++;
        var spans = _plan.Spans;
        long end = offset + length, decoded = 0;
        int nextSpan = 0;
        bool failed = false;
        try
        {
            // The threads take one span after the other from a shared counter: spans cost very differently
            // (stored, zero, Kraken), and the ranges Parallel.For hands out left half of the threads idle.
            Parallel.For(0, Math.Min(Threads, stored.Count), new ParallelOptions { MaxDegreeOfParallelism = Threads }, _ =>
            {
                var view = new StoredView(_storedSize);
                long done = 0;
                try
                {
                    for (int i; !Volatile.Read(ref failed) && (i = Interlocked.Increment(ref nextSpan) - 1) < stored.Count;)
                    {
                        var span = spans[stored.First + i];
                        long from = Math.Max(offset, span.UncompressedOffset);
                        long to = Math.Min(end, span.UncompressedOffset + span.UncompressedLength);
                        if (from >= to) continue;
                        view.Show(span.StoredOffset, stored.Data, stored.Start[i], stored.Start[i + 1] - stored.Start[i]);
                        var data = s_decodeSpan!(view, _layout, span);
                        int n = (int)(to - from);
                        Buffer.BlockCopy(data, (int)(from - span.UncompressedOffset), target, (int)(from - offset), n);
                        done += n;
                    }
                }
                catch { Volatile.Write(ref failed, true); throw; }
                Interlocked.Add(ref decoded, done);
            });
        }
        catch (AggregateException ex)
        {
            ExceptionDispatchInfo.Capture(ex.Flatten().InnerExceptions[0]).Throw();
        }
        if (decoded != length)
            throw new InvalidDataException($"NAPS range [0x{offset:x},+0x{length:x}) has only 0x{decoded:x} decoded bytes.");
    }

    /// <summary>One thread's read-only view of pfs_image.dat that holds the stored bytes of one span: the library's
    /// decoder sets Position and reads that span. A read anywhere else ends early, which the decoder reports.</summary>
    sealed class StoredView : Stream
    {
        readonly long _length;
        long _from;
        byte[] _data = Array.Empty<byte>();
        int _start, _count;

        public StoredView(long length) { _length = length; }

        public void Show(long storedOffset, byte[] data, int start, int count)
        {
            _from = storedOffset; _data = data; _start = start; _count = count;
        }

        public override bool CanRead => true;
        public override bool CanSeek => true;
        public override bool CanWrite => false;
        public override long Length => _length;
        public override long Position { get; set; }

        public override int Read(Span<byte> buffer)
        {
            long at = Position - _from;
            if (at < 0 || at >= _count) return 0;
            int n = (int)Math.Min(buffer.Length, _count - at);
            _data.AsSpan(_start + (int)at, n).CopyTo(buffer);
            Position += n;
            return n;
        }

        public override int Read(byte[] buffer, int offset, int count) => Read(buffer.AsSpan(offset, count));
        public override long Seek(long offset, SeekOrigin origin) => Position = origin switch
        {
            SeekOrigin.Begin => offset,
            SeekOrigin.Current => Position + offset,
            _ => _length + offset,
        };
        public override void Flush() { }
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }

    /// <summary>Index of the first span that ends past <paramref name="offset"/>. Spans are ascending in
    /// UncompressedOffset and cover the image contiguously (BuildPlan validates both).</summary>
    int FirstSpan(long offset)
    {
        var spans = _plan.Spans;
        int lo = 0, hi = spans.Count - 1, first = spans.Count;
        while (lo <= hi)
        {
            int mid = (lo + hi) >> 1;
            var s = spans[mid];
            if (s.UncompressedOffset + s.UncompressedLength > offset) { first = mid; hi = mid - 1; }
            else lo = mid + 1;
        }
        return first;
    }

    public byte[] DecompressRange(long offset, int length)
    {
        if (offset < 0 || length < 0 || offset + length > _total) throw new EndOfStreamException("read past the end of the inner image.");
        RangeCalls++; RangeBytes += length;
        if (s_decodeSpan == null) return ProsperoNapsImage.DecompressRange(_pfsImage, _layout, offset, length);
        if (length == 0) return Array.Empty<byte>();

        var spans = _plan.Spans;
        long end = offset + length;
        var result = new byte[length];
        int decoded = 0;
        for (int i = FirstSpan(offset); i < spans.Count; i++)
        {
            var span = spans[i];
            if (span.UncompressedOffset >= end) break;
            long from = Math.Max(offset, span.UncompressedOffset);
            long to = Math.Min(end, span.UncompressedOffset + span.UncompressedLength);
            if (from >= to) continue;
            var data = s_decodeSpan(_pfsImage, _layout, span);
            int n = (int)(to - from);
            Buffer.BlockCopy(data, (int)(from - span.UncompressedOffset), result, (int)(from - offset), n);
            decoded += n;
        }
        if (decoded != length)
            throw new InvalidDataException($"NAPS range [0x{offset:x},+0x{length:x}) has only 0x{decoded:x} decoded bytes.");
        return result;
    }

    byte[] Block(long index)
    {
        if (_map.TryGetValue(index, out var node))
        {
            _lru.Remove(node); _lru.AddFirst(node);
            return node.Value.data;
        }
        long off = index * _blockSize;
        int len = (int)Math.Min(_blockSize, _total - off);
        var data = DecompressRange(off, len);
        node = new LinkedListNode<(long, byte[])>((index, data));
        _lru.AddFirst(node); _map[index] = node;
        while (_lru.Count > _capacity)
        {
            var last = _lru.Last!;
            _map.Remove(last.Value.index);
            _lru.RemoveLast();
        }
        return data;
    }

    public void Read(long pos, byte[] buf, int offset, int count)
    {
        ArgumentNullException.ThrowIfNull(buf);
        if (pos < 0 || offset < 0 || count < 0 || offset > buf.Length - count) throw new ArgumentOutOfRangeException(nameof(pos));
        if (count > 0 && pos + count > _total) throw new EndOfStreamException("read past the end of the inner image.");
        while (count > 0)
        {
            long index = pos / _blockSize;
            int inBlock = (int)(pos - index * _blockSize);
            var data = Block(index);
            int n = Math.Min(count, data.Length - inBlock);
            if (n <= 0) throw new EndOfStreamException("read reached a truncated inner block.");
            Buffer.BlockCopy(data, inBlock, buf, offset, n);
            pos += n; offset += n; count -= n;
        }
    }

    public void Dispose() { _map.Clear(); _lru.Clear(); }
}
