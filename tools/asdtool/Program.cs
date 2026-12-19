// asdtool: a small command-line wrapper around the vendored AbleKit (vendor/AbleKit, pinned commit in PINNED_COMMIT).
// The Python app talks to it with JSON files; it never decodes audio itself (Python passes raw float32 samples).
//
//   asdtool read  <file.asd>                 -> JSON summary of an analysis file on stdout
//   asdtool write <job.json>                 -> writes the .asd named in the job; prints a JSON result
//   asdtool tags  <job.json>                 -> merges keywords into a folder's Live tag store (Live must be closed)
//   asdtool index <folder> [databaseFolder]  -> tags Live's own index holds for a folder (did the tags land?)
//   asdtool known [databaseFolder]           -> every tag keyword Live knows (to catch new spellings)
using System.Text.Json;
using System.Text.Json.Nodes;
using AbleKit.Analysis;
using AbleKit.Tags;

var json = new JsonSerializerOptions { WriteIndented = true };

try
{
    return args switch
    {
        ["read", var asd] => Read(asd),
        ["write", var job] => Write(job),
        ["tags", var job] => Tags(job),
        ["index", var folder] => Index(folder, null),
        ["index", var folder, var db] => Index(folder, db),
        ["known"] => Known(null),
        ["known", var db] => Known(db),
        _ => Usage(),
    };
}
catch (Exception ex)
{
    Console.WriteLine(new JsonObject { ["ok"] = false, ["error"] = ex.GetType().Name + ": " + ex.Message }.ToJsonString(json));
    return 1;
}

int Usage()
{
    Console.Error.WriteLine("usage: asdtool read <asd> | write <job.json> | tags <job.json> | index <folder> [db] | known [db]");
    return 2;
}

int Read(string path)
{
    var a = AnalysisFile.Read(path);
    var o = new JsonObject
    {
        ["ok"] = true,
        ["default_clip_saved"] = a.IsDefaultClipSaved,
        ["clip"] = JsonSerializer.SerializeToNode(new
        {
            a.Clip.LoopStart, a.Clip.LoopEnd, a.Clip.SampleOffset, a.Clip.HiddenLoopStart, a.Clip.HiddenLoopEnd,
            a.Clip.OutMarker, a.Clip.LoopOn, a.Clip.Sync, a.Clip.HiQ, a.Clip.Fade, a.Clip.SampleVolume,
            a.Clip.LaunchMode, a.Clip.LaunchQuantization, a.Clip.VelocityAmount,
        }),
        ["warp"] = JsonSerializer.SerializeToNode(new
        {
            a.Warp.IsWarped, Mode = a.Warp.Mode.ToString(), a.Warp.MarkersGenerated, a.Warp.NextMarkerId,
            a.Warp.TransientResolution, a.Warp.TransientLoopMode, a.Warp.TransientEnvelope,
            TimeSignature = $"{a.Warp.TimeSignature.Numerator}/{a.Warp.TimeSignature.Denominator}",
        }),
        ["markers"] = new JsonArray([.. a.Warp.Markers.Select(m => (JsonNode)new JsonArray(m.Beat, m.Seconds))]),
        ["transient_count"] = a.Audio.Transients.Count,
        ["transients"] = new JsonArray([.. a.Audio.Transients.Select(t => (JsonNode)new JsonArray(t.Position, t.Energy))]),
        ["head_table"] = new JsonArray([.. a.Audio.HeadTable.Select(h => (JsonNode)h)]),
        ["original_file_size"] = a.Audio.OriginalFileSize,
        ["overview_channels"] = a.Audio.Overview.ChannelCount,
        ["overview_bins"] = a.Audio.Overview.BinCount,
        ["has_tempo_estimate"] = a.Audio.TempoEstimate is not null,
    };
    Console.WriteLine(o.ToJsonString(json));
    return 0;
}

// Job: { "out": ".../song.flac.asd", "raw": ".../song.f32", "channels": 2, "file_size": 123,
//        "transients": [[frame, energy], ...], "markers": [[beat, seconds], ...] (>= 2),
//        "mode": "Beats" | "ComplexPro" | "Complex", "clip_start_beat": 0, "clip_end_beat": 512.0,
//        "template": optional Live-saved .asd whose clip and warp settings are reused,
//        "read_only": false, "transient_resolution": optional Beats "Preserve" index (Live default 6 = Transients),
//        optional clip settings: "loop_start_beat"/"loop_end_beat" (the loop brace), "loop_on",
//        "launch_mode" (0 Trigger, 1 Gate, 2 Toggle, 3 Repeat), "launch_quantization" (0 Global, 1 None, 2 8 Bars, 3 4 Bars,
//        4 2 Bars, 5 1 Bar, 6 1/2, 7 1/2T, 8 1/4, 9 1/4T, 10 1/8, 11 1/8T, 12 1/16, 13 1/16T, 14 1/32), "velocity" (0-1) }
int Write(string jobPath)
{
    var job = JsonNode.Parse(File.ReadAllText(jobPath))!.AsObject();
    var outPath = (string)job["out"]!;
    var channels = (int)job["channels"]!;
    var raw = File.ReadAllBytes((string)job["raw"]!);
    var samples = new float[raw.Length / 4];
    Buffer.BlockCopy(raw, 0, samples, 0, samples.Length * 4);

    var transients = job["transients"]!.AsArray()
        .Select(t => new Transient((int)t![0]!, (float)(double)t[1]!)).ToList();
    var markers = job["markers"]!.AsArray()
        .Select((m, i) => new WarpMarker((double)m![1]!, (double)m[0]!, i)).ToList();
    if (markers.Count < 2)
        throw new ArgumentException("a saved clip needs at least two warp markers (Live crashes on fewer)");

    var audio = AudioAnalysis.FromSamples(samples, channels, transients, (long)job["file_size"]!);
    var mode = Enum.Parse<WarpMode>((string?)job["mode"] ?? "ComplexPro");
    var start = (double?)job["clip_start_beat"] ?? 0;
    var end = (double?)job["clip_end_beat"] ?? markers[^1].Beat;

    AnalysisFile? template = null;
    if ((string?)job["template"] is { Length: > 0 } t0)
        template = AnalysisFile.Read(t0);

    var warp = (template?.Warp ?? new Warp()) with
    {
        IsWarped = true,
        Mode = mode,
        Markers = markers,
        NextMarkerId = markers.Count,
        MarkersGenerated = false,
        TransientResolution = (int?)job["transient_resolution"] ?? (template?.Warp ?? new Warp()).TransientResolution,
        // ADR 0078 item 1: a waltz's clip is 3/4 so Live numbers its bars like the app ("time_sig": [3, 4])
        TimeSignature = job["time_sig"] is JsonArray sig
            ? new TimeSignature((int)sig[0]!, (int)sig[1]!)
            : (template?.Warp ?? new Warp()).TimeSignature,
    };
    // Loop brace (AbleKit Clip docs): with Loop off, LoopStart/LoopEnd are the start/end markers and the brace is
    // remembered in HiddenLoopStart/End; with Loop on, LoopStart/LoopEnd are the brace and SampleOffset is the start
    // marker's distance from the loop start.
    var loopOn = (bool?)job["loop_on"] ?? false;
    var ls = (double?)job["loop_start_beat"] ?? start;
    var le = (double?)job["loop_end_beat"] ?? end;
    var baseClip = template?.Clip ?? new Clip();
    var clip = baseClip with
    {
        LoopOn = loopOn,
        LoopStart = loopOn ? ls : start,
        LoopEnd = loopOn ? le : end,
        SampleOffset = loopOn ? start - ls : 0,
        HiddenLoopStart = loopOn ? start : ls,
        HiddenLoopEnd = loopOn ? end : le,
        OutMarker = end,
        Sync = true,
        LaunchMode = (int?)job["launch_mode"] ?? baseClip.LaunchMode,
        LaunchQuantization = (int?)job["launch_quantization"] ?? baseClip.LaunchQuantization,
        VelocityAmount = (float?)(double?)job["velocity"] ?? baseClip.VelocityAmount,
    };

    var file = new AnalysisFile { Audio = audio, Warp = warp, Clip = clip, IsDefaultClipSaved = true };
    if (File.Exists(outPath))
        File.SetAttributes(outPath, FileAttributes.Normal);
    file.Write(outPath);
    if ((bool?)job["read_only"] ?? false)
        File.SetAttributes(outPath, FileAttributes.ReadOnly);

    var bytes = File.ReadAllBytes(outPath);
    var sha = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes));
    Console.WriteLine(new JsonObject { ["ok"] = true, ["out"] = outPath, ["sha256"] = sha, ["bytes"] = bytes.Length }.ToJsonString(json));
    return 0;
}

// Job: { "folder": "...", "assignments": [{ "file": "name.flac", "keywords": ["Key|A♯", ...] }], "replace": false }
// Keywords are merged with what the store already holds unless "replace" is true.
int Tags(string jobPath)
{
    var job = JsonNode.Parse(File.ReadAllText(jobPath))!.AsObject();
    var folder = (string)job["folder"]!;
    var replace = (bool?)job["replace"] ?? false;
    var existing = new FolderInfoReader().Read(folder);
    var list = new List<TagAssignment>();
    foreach (var a in job["assignments"]!.AsArray())
    {
        var rel = (string)a!["file"]!;
        var wanted = a["keywords"]!.AsArray().Select(k => (string)k!).ToList();
        if (!replace && existing.TryGet(Path.Combine(folder, rel), out var have))
            wanted = [.. have.Keywords.Concat(wanted).Distinct()];
        list.Add(new TagAssignment { RelativePath = rel, Keywords = wanted });
    }
    var n = new FolderInfoWriter().Apply(folder, list);
    Console.WriteLine(new JsonObject { ["ok"] = true, ["files_tagged"] = n }.ToJsonString(json));
    return 0;
}

int Index(string folder, string? db)
{
    var info = new FileIndexReader(db ?? DefaultDb()).Read(folder);
    var arr = new JsonArray([.. info.Entries.Select(e => (JsonNode)new JsonObject
    {
        ["file"] = e.RelativePath,
        ["keywords"] = new JsonArray([.. e.Keywords.Select(k => (JsonNode)k!)]),
    })]);
    Console.WriteLine(new JsonObject { ["ok"] = true, ["entries"] = arr }.ToJsonString(json));
    return 0;
}

int Known(string? db)
{
    var k = new FileIndexReader(db ?? DefaultDb()).ReadKnownKeywords();
    Console.WriteLine(new JsonObject { ["ok"] = true, ["keywords"] = new JsonArray([.. k.Order().Select(x => (JsonNode)x!)]) }.ToJsonString(json));
    return 0;
}

// Live's database lives in ~/Library/Application Support/Ableton/Live Database on macOS.
static string DefaultDb() =>
    Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
        "Library", "Application Support", "Ableton", "Live Database");
