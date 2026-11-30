# Desktop interface direction

The interface is a TV capture utility for Windows and Mac. Its primary job is
to show the picture and make connection, capture and audio controls predictable.
The owner rejected the dark mint dashboard and the first modal wizard as generic.

References: Anthropic's frontend-design skill; Microsoft Fluent 2 layout and
dialog guidance; OBS's separation of preview, source controls and audio.

Palette: app chrome #f3f3f3, tool surfaces #ffffff, dividers #dedede,
primary text #202020, secondary text #626262, action blue #0067c0.
The preview itself is black. Color marks actions and actual state.

Typography: Segoe UI on Windows and the system UI face on Mac, deliberately
following desktop utility conventions. Body 13px; control headings 14px;
setup headings 22px. Labels are sentence case and left aligned.

Layout:

```text
SharpCapture                            TV connection   Quit
-----------------------------------------------------------
                                     | Capture
           TV preview                | Source
                                     | Resolution / rate
                                     | Start / Stop
-----------------------------------------------------------
Preview status       Full screen     | Connection details
Audio / volume / sync                |
-----------------------------------------------------------
Status or recovery instruction
```

Use one docked control area and a large preview, rather than repeated cards.
Setup has one input at a time with fixed header and footer; only its body
scrolls. At narrow widths the controls follow the preview in normal flow.
Keep technical diagnostics and manual pairing fields in a disclosure.

Review: the distinction comes from a working video monitor and familiar
desktop tool hierarchy, not added decoration. Native system typography is
appropriate here; replacing it with a fashionable display face would make
the utility harder to use. No promotional headline, decorative badge grid,
animated background, emoji logo or blur treatment is needed.
