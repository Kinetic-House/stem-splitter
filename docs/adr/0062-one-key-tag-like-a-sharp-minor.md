# 0062 One key tag, written like the file names (A#m)

Date: 2026-12-10. Decided by Andy after checking the format-proof tags in Live's browser (they showed correctly).

The key goes into Live as ONE tag that holds key and quality together, spelled as in the file names: `Key|A#m`,
`Key|C`, `Key|F#m`. This replaces the two Live-style tags (`Key|A♯` + `Key|Minor`) from ADR 0057. Sharps only, short
form, same as the names (ADR 0027/0030).

Note: Live's own key filter uses its built-in Key values, so the app's single tag is a custom value under the Key
group. Check on the next proof run that Live shows it next to its built-in ones and doesn't merge or drop it.
