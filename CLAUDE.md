# Stem app: notes for Claude

## UI work
Read docs/DESIGN.md before creating or changing any UI, and take every colour, size, spacing and radius from its tokens (the `:root` block at the top of app/ui/app.css, which also holds the stem, part and marker colours that app/ui/core.js reads with `tok()`). Section 9 lists sizes the JavaScript depends on.
For a new screen or component, consult the UX Engine skills first (ux-intent-discovery, then the ones it names). To fix an existing screen, ux-auditor.
