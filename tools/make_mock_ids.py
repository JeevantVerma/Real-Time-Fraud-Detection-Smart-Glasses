"""Mock SPECIMEN staff ID cards for the own-device (T3) document and face-to-ID tests.

    python tools/make_mock_ids.py

Reads consenting team members' portraits from deliverables/mock_ids/portraits/*.jpg
(one front-facing photo each, file name = first name) and writes, into deliverables/mock_ids/:
  genuine/   one card per person per design, saved once as JPEG (an unedited original)
  tampered/  digital edits of genuine cards, re-saved as JPEG the way a forger would:
             - photo_swap: another member's portrait pasted over the photo (also the
               face-to-ID impostor case: right card, wrong face)
             - text_edit:  the ID number / name changed by pasting a patch with new text
  index.csv  card, person, design, kind, edit
Everything is fictional — invented organisation, names and numbers — and every card carries
SPECIMEN marks. Never print or use these as real identification. deliverables/ is gitignored.
"""

import csv
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "deliverables" / "mock_ids"
PORTRAITS = BASE / "portraits"
FONT_DIR = Path(r"C:\Windows\Fonts")
W, H = 1012, 638  # ID-1 card at 300 dpi

DESIGNS = [  # (organisation line, card title, header colour, accent colour)
    ("CENTRAL INFRASTRUCTURE AUTHORITY", "EMPLOYEE IDENTITY CARD", (22, 60, 120), (230, 120, 20)),
    ("NATIONAL GRID OPERATIONS BOARD", "STAFF PHOTO IDENTITY CARD", (20, 100, 70), (200, 160, 30)),
    ("STATE DATA CENTRE DIRECTORATE", "OFFICIAL IDENTITY CARD", (110, 30, 40), (40, 90, 150)),
]
DESIGNATIONS = ["Assistant Section Officer", "Senior Technical Officer", "Control Room Engineer"]


def font(name, size):
    for f in (name, "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(str(FONT_DIR / f), size)
        except OSError:
            continue
    return ImageFont.load_default()


def portrait(path, size=(250, 320)):
    if path is None:  # placeholder silhouette for a dry run without photos
        img = Image.new("RGB", size, (210, 215, 222))
        d = ImageDraw.Draw(img)
        d.ellipse((75, 50, 175, 170), fill=(150, 155, 165))
        d.ellipse((35, 180, 215, 400), fill=(150, 155, 165))
        return img
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return ImageOps.fit(img, size, centering=(0.5, 0.38))


def card(design, person, pic, emp_id, rng):
    org, title, head, accent = DESIGNS[design]
    img = Image.new("RGB", (W, H), (246, 244, 238))
    d = ImageDraw.Draw(img)
    for y in range(0, H, 6):  # faint background guilloche-like lines
        d.line([(0, y), (W, y + rng.randint(-3, 3))], fill=(236, 233, 225), width=1)
    d.rectangle((0, 0, W, 120), fill=head)
    d.ellipse((24, 18, 108, 102), outline=(255, 255, 255), width=4)          # fictional emblem
    d.text((66, 60), "CIA" if design == 0 else ("NGB" if design == 1 else "SDC"), font=font("arialbd.ttf", 22),
           fill=(255, 255, 255), anchor="mm")
    d.text((130, 28), org, font=font("arialbd.ttf", 34), fill=(255, 255, 255))
    d.text((130, 74), title, font=font("arial.ttf", 26), fill=(235, 235, 235))
    d.rectangle((0, 120, W, 130), fill=accent)
    img.paste(pic, (40, 160))
    d.rectangle((40, 160, 290, 480), outline=(60, 60, 60), width=2)
    fields = [("Name", person["display"]), ("Designation", DESIGNATIONS[design]), ("Employee ID", emp_id),
              ("Date of Birth", person["dob"]), ("Blood Group", person["blood"]), ("Valid Till", "31/12/2028")]
    y = 165
    for label, value in fields:
        d.text((330, y), label, font=font("arial.ttf", 22), fill=(90, 90, 90))
        d.text((540, y - 2), value, font=font("arialbd.ttf", 27), fill=(20, 20, 20))
        y += 52
    d.text((330, y + 10), "Issuing Authority", font=font("arial.ttf", 20), fill=(90, 90, 90))
    d.line([(560, y + 40), (800, y + 28)], fill=(30, 30, 110), width=3)    # signature stroke
    d.rectangle((0, H - 70, W, H), fill=head)
    d.text((W / 2, H - 35), "SPECIMEN  -  FICTIONAL TEST CARD  -  NOT VALID FOR IDENTIFICATION",
           font=font("arialbd.ttf", 24), fill=(255, 255, 255), anchor="mm")
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))                          # diagonal SPECIMEN watermark
    od = ImageDraw.Draw(over)
    od.text((W / 2, H / 2), "SPECIMEN", font=font("arialbd.ttf", 150), fill=(200, 30, 30, 55), anchor="mm")
    over = over.rotate(18, resample=Image.BICUBIC)
    return Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")


def text_edit(img, design, rng):
    """Change the Employee ID: paste a patch of background with new digits, like a quick forgery."""
    out = img.copy()
    d = ImageDraw.Draw(out)
    y = 165 + 2 * 52 - 2
    d.rectangle((536, y - 4, 900, y + 34), fill=(244, 242, 236))
    new_id = f"{DESIGNS[design][0][:3]}/{rng.randint(10000, 99999)}"
    d.text((540, y), new_id, font=font("arialbd.ttf", 27), fill=(25, 25, 25))
    return out


def main():
    rng = random.Random(7)
    files = sorted(PORTRAITS.glob("*.jp*g")) + sorted(PORTRAITS.glob("*.png"))
    dry_run = not files
    people = []
    names = {"jeevant": "Test Officer A", "yuvansh": "Test Officer B"}  # fictional names on the cards
    for i, f in enumerate(files or [None, None]):
        key = f.stem.lower() if f else f"placeholder{i + 1}"
        people.append({"key": key, "display": names.get(key, f"Test Officer {chr(65 + i)}"),
                       "dob": f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(1975, 1999)}",
                       "blood": rng.choice(["A+", "B+", "O+", "AB+"]), "pic": portrait(f)})
    out = BASE / ("_dry_run" if dry_run else "")
    (out / "genuine").mkdir(parents=True, exist_ok=True)
    (out / "tampered").mkdir(parents=True, exist_ok=True)
    rows = []
    for design in range(len(DESIGNS)):
        for i, p in enumerate(people):
            emp_id = f"{DESIGNS[design][0][:3]}/{rng.randint(10000, 99999)}"
            g = card(design, p, p["pic"], emp_id, rng)
            name = f"d{design + 1}_{p['key']}"
            g.save(out / "genuine" / f"{name}.jpg", quality=92)
            rows.append((f"genuine/{name}.jpg", p["key"], design + 1, "genuine", ""))
            # tampered versions start from the saved genuine JPEG (double compression, as in real edits)
            base = Image.open(out / "genuine" / f"{name}.jpg").convert("RGB")
            if (design + i) % 2 == 0:
                other = people[(i + 1) % len(people)]
                t = base.copy(); t.paste(other["pic"], (40, 160))
                ImageDraw.Draw(t).rectangle((40, 160, 290, 480), outline=(60, 60, 60), width=2)
                edit = f"photo_swap:{other['key']}"
            else:
                t = text_edit(base, design, rng); edit = "text_edit:employee_id"
            t.save(out / "tampered" / f"{name}_{edit.split(':')[0]}.jpg", quality=rng.choice([85, 90, 95]))
            rows.append((f"tampered/{name}_{edit.split(':')[0]}.jpg", p["key"], design + 1, "tampered", edit))
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("card", "person", "design", "kind", "edit")] + rows)
    print(("DRY RUN (no portraits found, placeholders used) -> " if dry_run else "") + str(out),
          f"| {sum(r[3] == 'genuine' for r in rows)} genuine, {sum(r[3] == 'tampered' for r in rows)} tampered")


if __name__ == "__main__":
    main()
