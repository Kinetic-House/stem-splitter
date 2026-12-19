# asdtool

Command-line wrapper around AbleKit (vendored in `vendor/AbleKit`, pinned commit in `PINNED_COMMIT`, MIT).
Build on the Mac (needs the .NET 10 SDK, e.g. `brew install dotnet`):

    cd tools/asdtool
    dotnet publish -c Release -r osx-arm64 --self-contained -p:PublishSingleFile=true -o bin

Then `tools/asdtool/bin/asdtool read some.flac.asd`. See `Program.cs` for the commands and job formats.
