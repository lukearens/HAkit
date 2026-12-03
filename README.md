# Acty Flare Studio

Design 3D-printable **fender flares and a front bumper lip for the Honda Acty truck (HA3 / HA4)**. You see them on
a 3D scan of the truck and get print-ready **Bambu Studio 3MF files**: pieces already split to fit your printer,
turned to their best printing side and laid out on plates.

![Acty Flare Studio](docs/hero.png)

## What it does

- **One profile for everything.** Front flares, rear flares and the bumper lip all share one cross-section. Drag
  its handles to change the face angle, the curve and how far it stands out.
- **Fitted to the truck.** Everything is measured from a 3D scan of an HA4:
  - The front flares follow the wheel arch, then turn forward along the bottom of the door.
  - The rear flares follow the metal edge of the opening and stay under a bed side folded out flat.
  - The bumper lip follows the bottom edge of the bumper round the front corners.
- **An OEM-style seam.** The bumper lip and the front flare meet on the door's front shut line with a tight,
  even gap. The door is hinged there, so both parts ease down to a slimmer shared profile at the seam. Behind the
  seam the lip's end is relieved (hidden from view) along the path the door piece takes as the door opens.

  ![The seam on the door shut line](docs/seam.png)
- **Wheels and tyres.** Enter tyre width, aspect ratio, wheel diameter, wheel width, offset (ET) and spacer
  thickness. The tyres are drawn on the truck, and the app tells you:
  - how far the flares cover the tyre (or how far it pokes out);
  - how much room there is above the tyre, and how far off your speedo will read.

  One click makes the flares stand out far enough to cover the tyres. The rear flares keep clear of the tyres too.
- **Hidden mounting.** Choose a mounting foot with push-in trim clips and tape (OE style) or recessed bolt pockets.
- **Ready-to-print 3MFs.** Each piece is a hollow shell open underneath, so supports go inside where you can't see
  them. Printer and filament settings are filled in for the Bambu Lab P2S, H2C or H3C with PETG HF or ASA.

![Side view](docs/side.png)

## Quick start

You need **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/)). Bambu Studio is optional but
recommended: with it installed, the 3MFs carry complete printer settings.

**Windows:** double-click **`Start Flare Studio.bat`**.

**macOS / Linux:**

```sh
./start.sh
```

The first start installs the two Python packages it needs (`numpy`, `manifold3d`). The app then opens in your
browser at `http://localhost:8765`. It runs only on your computer and nothing is uploaded. The 3D view loads
three.js from a CDN, so the first start needs an internet connection.

To run it by hand:

```sh
pip install -r requirements.txt
python app.py            # --port 9000 to pick a port, --no-open to not open a browser
```

## Using it

1. **Profile:** drag the handles in the cross-section, bottom left of the 3D view:
   - square handle: face angle;
   - round handles: the curve;
   - diamond: how far it stands out, and how far the lip hangs into the opening.
2. **Wheels & tyres:** enter your setup and check the coverage readout.
3. **Bumper lip:** set the seam gap and how far the parts stand out where they meet.
4. **Make print files:** choose the printer, filament and which parts to make. You get one 3MF per flare (and one
   for the lip) in the `3mf` folder. Open them in Bambu Studio and print.

**Export** saves your design as a small `.json` file you can share with other Acty owners. **Import** loads one.

## Fitting

1. Print in **PETG HF**, or in **ASA** if you want the parts to last in the sun.
2. Push trim clips into the mounting foot.
3. Put automotive double-sided tape along the foot.
4. Offer each piece up, mark the clip holes, and drill.
5. Press the pieces on. Their ends butt together.

## Accuracy notes

- **Scan.** The scan is of one HA4. HA3 bodies are the same shape, but check the fit before drilling.
- **Tyre width on wider rims.** Tyre widths on other rims use the usual rule: about 0.4 in of tyre width per
  1 in of rim width. Real sidewalls vary by brand.
- **"Room above".** This is measured at the scan's ride height and does not include suspension travel.
- **Door hinge.** The scan doesn't show the hinge. Its axis is placed where the stock door's front edge has to swing
  to clear the bumper (5 mm inside the skin, 25 mm behind the seam). Open the door slowly the first time. If the
  pieces touch, lower **Stand-out at the seam**.

## Project layout

| Path | What it is |
| --- | --- |
| `app.py` | Local web server for the app (Python standard library only) |
| `web/` | The app's page: three.js viewer and profile editor |
| `source/make_flare.py` | The generator: geometry, splitting, plate layout and 3MF writing. Also runs from the command line: `python source/make_flare.py . --set FLARE_OUT=50` |
| `source/*.npy` | Measurements from the scan (body mesh, arch, bumper lip line) |
| `tools/` | `measure_lip.py` (re-measures the bumper line from the scan), `check_3mf.py` (checks every part in a 3MF is a valid solid) |
| `legacy/` | The older desktop (Tk) window |

Set `BAMBU_STUDIO` to Bambu Studio's install folder if it isn't found automatically.

## Licence

MIT, see [LICENSE](LICENSE). Not affiliated with or endorsed by Honda. "Honda" and "Acty" are trademarks of
Honda Motor Co., Ltd.
