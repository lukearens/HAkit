# HAkit

Design 3D-printable **fender flares and a front bumper lip for the Honda Acty truck (HA3 / HA4)**. You see them on
a 3D scan of the truck and get print-ready **Bambu Studio 3MF files**: pieces already split to fit your printer,
turned to the stable printing side that needs the fewest supports, one piece per plate.

![HAkit](docs/hero.png)

## What it does

- **One profile for everything.** Front flares, rear flares and the bumper lip all share one cross-section. Drag
  its handles to change the face angle, the curve and how far it stands out.
- **Fitted to the truck.** Everything is measured from a 3D scan of an HA4:
  - The front flares follow the wheel arch and round forward into the bumper lip. Their ends narrow like the rear
    flares' legs and finish in a smooth, rounded end. Each kind of part can be turned on or off.
  - The rear flares follow the metal edge of the opening and stay under a bed side folded out flat.
  - The bumper lip hangs under the bumper, round the front corners.
- **Under-lip that flows into the flares.** The bumper lip mounts underneath the bumper on a tab, with its top
  flush with the bumper's bottom edge. Along the side it runs level under the door to the wheel arch, where it
  rounds up into the front flare as one line. The top of the lip stays a few mm below the bottom of the door,
  and the flare is split level with the door bottom, so the door never touches it. Turn the lip off and the
  front flares end at the bottom of the arch instead.

  ![The under-lip rounding up into the front flare](docs/seam.png)
- **Wheels and tyres.** Enter tyre width, aspect ratio, wheel diameter, wheel width, offset (ET) and spacer
  thickness. The tyres are drawn on the truck, and the app tells you:
  - how far the flares cover the tyre (or how far it pokes out);
  - how much room there is above the tyre, and how far off your speedo will read.

  One click makes the flares stand out far enough to cover the tyres. The rear flares keep clear of the tyres too.
- **Hidden mounting.** Each flare sits flat against the body on push-in trim clips and tape, like OEM parts. The bumper lip mounts the same way on a tab under the bumper. Nothing shows from outside.
- **Room for fiberglass.** Wrapping the parts? Set **Fiberglass allowance** in the Print card to the thickness of the
  finished layer. The gaps at the door and under a folded-flat bed side are printed that much wider, so they come out
  right after wrapping.
- **Ready-to-print 3MFs.** Each flare piece is filled down to the body line (the slicer prints that as sparse
  infill), so it lies exactly flat on its back and needs next to no supports. Clips get a pocket each, reached from
  under the lip. Pieces join with a dovetail tongue on the back that holds them in line while the glue sets. Printer and filament settings are filled in for the Bambu Lab P2S, H2C or H3C with PETG HF or ASA.

![Side view](docs/side.png)

## Quick start

**1. Get the prerequisites.**
- Install [Python](https://www.python.org/downloads/) (3.10 or newer).
- Download this app: the green **Code** button at the top of this page, then **Download ZIP**, then unzip it.

**2. Run the app.** In the unzipped folder, double-click **`Start HAkit.bat`**. On a Mac, double-click
**`Start HAkit.command`** instead. The first time, macOS may block it: right-click it, choose **Open**, then
**Open** again. On Linux, run `./start.sh`.

The app opens in your browser. The first start takes a minute and needs an internet connection: it installs two
Python packages and loads the 3D viewer. Everything runs on your own computer and nothing is uploaded.

Optional: install [Bambu Studio](https://bambulab.com/en/download/studio) too, so the print files carry complete
printer settings.

## Using it

1. **Profile:** drag the handles in the cross-section, in the Profile card of the side panel:
   - square handle: face angle;
   - round handles: the curve;
   - diamond: how far it stands out, and how far the lip hangs into the opening.
2. **Wheels & tyres:** enter your setup and check the coverage readout.
3. **Bumper lip:** turn it on or off, and set the gap under the door and the mounting tab.
4. **Make print files:** choose the printer and filament, and which parts to make, in the Print card, then press
   **Make print files**. Start with **Make a fit test piece**: two small parts to try the glue joint and a trim clip
   before you print the big pieces. Then make the real ones. You get one 3MF per flare (and one for the lip) in the
   `3mf` folder. Open them in Bambu Studio and print.

Only the files you make again are replaced. If you saved your own changes over one in Bambu Studio, your version is
kept next to it as a "saved copy".

**Export** saves your design as a small `.json` file you can share with other Acty owners. **Import** loads one.

## Accuracy notes

- **Scan.** The scan is of one HA4. HA3 bodies are the same shape, but check the fit before drilling.
- **Tyre width on other rims.** A tyre's listed width (the 145 in 145/80R12) is measured on one particular rim
  width. On a wider rim the sidewalls are pulled further apart, so the tyre gets wider. The app adds about 10 mm of
  tyre width for every inch of extra rim width, and takes it off for a narrower rim. This is the tyre industry's
  standard estimate for tyre size charts. Real tyres vary a little by brand, so check the maker's spec for a
  tight fit.
- **"Room above".** This is measured at the scan's ride height and does not include suspension travel.

## Project layout

| Path | What it is |
| --- | --- |
| `app.py` | Local web server for the app (Python standard library only) |
| `web/` | The app's page: three.js viewer and profile editor |
| `source/make_flare.py` | The generator: geometry, splitting, plate layout and 3MF writing. Also runs from the command line: `python source/make_flare.py . --set FLARE_OUT=50` (add `--fit-test` for only the test piece) |
| `source/*.npy` | Measurements from the scan (body mesh, arch, bumper lip line) |
| `tools/` | `measure_lip.py` (re-measures the bumper line from the scan), `check_3mf.py` (checks every part in a 3MF is one clean solid, as a slicer reads it) |
| `legacy/` | The older desktop (Tk) window |

Set `BAMBU_STUDIO` to Bambu Studio's install folder if it isn't found automatically.

## Licence

MIT, see [LICENSE](LICENSE). Not affiliated with or endorsed by Honda. "Honda" and "Acty" are trademarks of
Honda Motor Co., Ltd.
