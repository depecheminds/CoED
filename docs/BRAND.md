<div align="center">

<img src="brand/logo-signed-light.png" width="420" alt="]CoED, by Emmanuel D.">

# The ED family: brand guide

*How every "ED" app looks, so they all feel like one family*

</div>

> 🇫🇷 **En bref.** Toutes les applis « ED » partagent la même identité : l'invite `]` de l'Applesoft, le nom en pixels, les lettres **ED** aux six bandes de couleur, un curseur plein, et un petit « by Emmanuel D. » discret dans un coin. ED, ce sont les initiales de l'auteur, Emmanuel D. Ce guide donne les couleurs, la police, le générateur de logo (`tools/mklogo.py --prefix Xy` pour une nouvelle appli), les composants d'interface et le squelette de README à reprendre.

---

## 1. The idea

**ED** is the author's initials: **E**mmanuel **D**. Every app of the family is named *something* + ED (CoED = **Co**GS + ED) and wears the same mark:

```
]CoED█
     by Emmanuel D.
```

| Part | Meaning | Look |
|:--|:--|:--|
| `]` | the Applesoft BASIC prompt: "the machine is ready" | 2× pixels, plain ink |
| `Co` | the app's own prefix (the only part that changes) | 2× pixels, plain ink |
| `ED` | the family, the author's initials | 2× pixels too, filled with the six period stripes |
| `█` | the blinking block cursor of the Apple II | size of a 2× character cell |
| `by Emmanuel D.` | the signature | 1× pixels, grey, small, bottom right |

The whole name is **one size**: the family shows through its colors, not by shouting. (`mklogo.py --style big` and `--style cursor` exist for experiments, but `even` is the family style.)

Everything is drawn on a pixel grid with the 5×7 font. No curves, no gradients, no anti-aliasing. The mark evokes the late-1970s/80s home computers without copying anyone's logo: there is **no apple shape**, no Apple trademark, and the stripes fill our own letters.

---

## 2. The logo files

All in [`docs/brand/`](brand/), SVG (sharp at any size) and PNG.

| File | Use it for |
|:--|:--|
| `logo-dark` | on black or very dark backgrounds |
| `logo-light` | on white or light backgrounds |
| `logo-phosphor`, `logo-amber` | monochrome monitor look (glow and light scanlines) |
| `logo-signed-dark`, `-light`, `-phosphor` | the logo with the signature, for README headers, posters |
| `banner` | README header (signed, on black) |
| `icon`, `icon-phosphor`, `icon-gs` | square app icon: ED in stripes over a cursor (black, green, IIGS blue) |
| `favicon.svg`, `favicon-32.png` | browser tab icon |
| `mark.svg`, `mark-signed.svg` | for web pages: no colors inside, one CSS class per color (`fg`, `cur`, `s0`…`s5`, `sig`), so the page paints it to match its theme |

<p>
<img src="brand/logo-dark.png" height="60" alt="logo-dark">&nbsp;
<img src="brand/logo-phosphor.png" height="60" alt="logo-phosphor">&nbsp;
<img src="brand/logo-amber.png" height="60" alt="logo-amber">&nbsp;
<img src="brand/icon-512.png" height="60" alt="icon">&nbsp;
<img src="brand/icon-gs-512.png" height="60" alt="icon-gs">
</p>

**Do**: keep the pixels square (scale by whole numbers when you can), keep space around the mark (at least one 2× character on each side), use `logo-light` on light backgrounds.

**Don't**: stretch it, round the pixels, recolor the stripes, put the stripes on the prefix, add an apple, or remove the signature from signed versions.

### Making the logo of a new ED app

```sh
python3 tools/mklogo.py --prefix Mu --out /path/to/MuED/docs/brand
```

This writes the whole set above for **MuED**. Keep the prefix short (1 to 4 characters reads best). Then copy `mark.svg`, `mark-signed.svg` and `favicon.svg` into the app's web folder.

---

## 3. Colors

**The six stripes** (top to bottom, in the letters E and D):

| | Hex | |
|:--|:--|:--|
| 🟩 | `#5EBD3E` | green |
| 🟨 | `#FFB900` | yellow |
| 🟧 | `#F78200` | orange |
| 🟥 | `#E23838` | red |
| 🟪 | `#973999` | purple |
| 🟦 | `#009CDF` | blue |

**Screens and surfaces**

| Name | Hex | Where |
|:--|:--|:--|
| Phosphor green | `#33FF33` (dim `#1D8F1D`) | 8-bit look, default |
| Phosphor amber | `#FFB000` (dim `#8F6200`) | 8-bit look, amber monitor |
| Phosphor white | `#E8E8E8` (dim `#808080`) | 8-bit look, white monitor |
| Ink | `#000000` | 8-bit background, IIGS text and borders |
| Paper | `#FFFFFF` | IIGS windows, menu bar |
| Desktop | `#5B6AC9` | IIGS desktop (with a faint 4 px checker) |
| Chip purple | `#9C4FD2` | IIGS category chips |
| LED read / write | `#2FE05A` / `#FFAA00` | activity lights |

In the 8-bit look **everything is one phosphor color**, logo included: an Apple //e on a green monitor had no colors. The stripes appear in the IIGS look, in icons and in the README.

---

## 4. Font

One font everywhere: **CoGS5x7**, a 5×7 pixel font with French accents, built by [`tools/mkfont.py`](../tools/mkfont.py) from the Adafruit GFX classic glyphs (BSD license, see [`tools/glcdfont.c`](../tools/glcdfont.c)). Use it at **16 px** (one pixel = 2 screen pixels) for text and **8 px** only for the signature. The logo generator uses the very same glyph table, so logo and interface match pixel for pixel.

---

## 5. Interface components

Each app offers the same two looks, switched by clicking the logo or the **IIGS LOOK / 8-bit look** button, plus FR / EN and a phosphor choice. Class names below are from [`coed/static/style.css`](../coed/static/style.css): copy them.

| Component | 8-bit look (`body.t8`) | IIGS look (`body.tgs`) |
|:--|:--|:--|
| Menu bar `#menubar` | phosphor on black, logo at left (`mark.svg`, 21 px high, ink on the phosphor bar) | white bar, black line under it, logo in stripes |
| Window `.win` + `.title` | phosphor frame, inverse UPPERCASE title | white window, hard black shadow, striped title bar, close box `.box` |
| Button `button.btn` | `<LIKE THIS>` in uppercase, inverse on hover | rounded white button, black when pressed |
| Tip `.tip` | phosphor bar on the left | pale yellow note with a black frame |
| Chip `.chip` | thin phosphor frame | purple frame |
| LED `.led.r` / `.led.w` | green / orange dot with glow | same |
| Signature `#sig` | 8 px, dim phosphor, bottom right | 8 px, white on the desktop, bottom right |

Writing rules: short sentences, both languages for every word on screen (`T("français", "English")`), a tip on every screen that explains what it is for, and an honest "what it cannot do" section.

**The signature** is always the text `by Emmanuel D.`, at the bottom right, small and half transparent (it gets clearer on hover). It never covers a button and is hidden when printing.

---

## 6. README template

Every ED app README follows this skeleton, in English (`README.md`) with a French twin (`LISEZMOI.md`) linked at the top of each:

```markdown
<div align="center">
<h1><img src="docs/brand/banner.png" width="560" alt="]XyED, by Emmanuel D."></h1>

**One line: what it is**

*Look · languages · where it runs*

🇫🇷 **[Lire en français → LISEZMOI.md](LISEZMOI.md)**

<img src="docs/screenshots/en-8-….png" width="49%"> <img src="docs/screenshots/en-gs-….png" width="49%">
</div>

> **Unofficial.** (if it works with someone else's product: say so clearly)

## Contents
1. What is this? (start here)        <- for someone who has never heard of it
2. What it can do                     <- with screenshots
3. What it cannot do, and why
4. Install, step by step              <- every click, with the real menu names
5. First steps
6. … (accounts, remote access, as needed)
7. A tour of every screen
8. Troubleshooting                    <- symptom -> cause -> fix tables
9. Updating, settings reference
10. How it works inside
11. Credits and licenses               <- end with a link to docs/BRAND.md

<div align="center"><sub>]RUN XYED</sub></div>
```

Screenshots: both looks, both languages, named `fr-8-name.png`, `en-gs-name.png`, in `docs/screenshots/`.
