# Samples

All synthetic, made for this project and free to reuse under the repository's MIT license.

| File | What it is | Made by |
|---|---|---|
| `team-sync-talk.m4a` | 90 s fictional team meeting with four action items | `say` reading `scripts/sample-src/team-sync-talk.txt` |
| `how-it-works.mp4` | 48 s, five slides with narration | AppKit-drawn slides + `say` (`scripts/sample-src/slides-narration.txt`) |
| `garden-handbook.pdf` | three-page fictional volunteer handbook | `offline_summariser.pdf.write_pdf` from `scripts/sample-src/garden-handbook.md` |
| `garden-handbook-scan.pdf` | the same handbook as page images with no text layer, like a scan | `pdftoppm` + `ffmpeg` pages wrapped by `offline_summariser.pdf.write_image_pdf` |
| `rainwater-tank-guide.html` | fictional blog post with menus, a script, an aside and a footer | written by hand |

Rebuild all but the HTML page with `make samples` (macOS; the scan also needs poppler).
