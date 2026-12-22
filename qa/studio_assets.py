"""Decode the shipped WebPs on loopback. Check all poses and wardrobe tiles, including rare items."""
from pathlib import Path
from shutil import which
import ast
import json
from playwright.sync_api import sync_playwright
from voice import BASE


def check(browser):
    project = Path(__file__).resolve().parents[1]
    manifest = json.loads((project / "frontend/src/components/wardrobePieces.json").read_text())
    source = ast.parse((project / "backend/app/wardrobe.py").read_text())
    catalog = next(ast.literal_eval(stmt.value) for stmt in source.body if isinstance(stmt, ast.Assign)
                   and getattr(stmt.targets[0], "id", None) == "CATALOG")
    assert set(manifest) == {piece["id"] for piece in catalog} | {"pin"}
    assert len(manifest) == 30

    p = browser.new_page()
    p.route("https://**", lambda r: r.abort())
    p.goto(BASE + "/ready")
    art = sorted((project / "frontend/public/art").glob("*-720.webp"))
    assert len(art) == 28
    textures = {"/art/" + path.name: [720, 1368] for path in art}
    textures["/journey/compass.webp"] = [384, 144]
    for prop, size in (("padlock", 128), ("token", 128), ("trunk", 384), ("trunk-open", 384)):
        textures[f"/journey/{prop}.webp"] = [size, size]
    for actor in ["parrot", "bunny", "bear", "fox", "cat", "lumi"]:
        for state in ("idle", "point", "celebrate"):
            textures[f"/mascots/{actor}-{state}.webp"] = [256, 256]
    for key, size in (("apron",960),("walnut",442),("counter",442),("window",1152)):
        textures[f"/journey/london-{key}.webp"] = [960, size]
    for url, expected in textures.items():
        actual = p.evaluate("""async url => {
            const image = new Image();
            image.src = url;
            await image.decode();
            return [image.naturalWidth, image.naturalHeight];
        }""", url)
        assert actual == expected, (url, actual, expected)
    print("PASS 28 backgrounds, compass, 4 reward textures and 18 static poses")
    for actor in ["yappo", "bunny", "bear", "fox", "cat", "lumi", "wardrobe"]:
        name = "wardrobe" if actor == "wardrobe" else actor + "-studio"
        columns, rows = (5, 6) if actor == "wardrobe" else (12, 5)
        result = p.evaluate("""async ([name,cols,rows]) => {
          const image = new Image();
          image.src = '/mascots/' + name + '.webp';
          await image.decode();
          if (image.width !== 256*cols || image.height !== 256*rows) return ['size'];
          const canvas = document.createElement('canvas');
          canvas.width = canvas.height = 256;
          const ctx = canvas.getContext("2d",{willReadFrequently:true});
          const issues = [];
          for (let row=0; row<rows; row++) {
            const silhouettes = new Set();
            for (let col=0; col<cols; col++) {
              ctx.clearRect(0,0,256,256);
              ctx.drawImage(image,256*col,256*row,256,256,0,0,256,256);
              const pixels = ctx.getImageData(0,0,256,256).data;
              let area = 0, border = 0;
              for (let y=0;y<256;y++) for(let x=0;x<256;x++) {
                if (pixels[(y*256+x)*4+3]<128) continue;
                area++;
                if (x===0 || y===0 || x===255 || y===255) border++;
              }
              if (area<100 || border) issues.push({row,col,area,border});
              silhouettes.add(area);
            }
            if (silhouettes.size < 3) issues.push({row, motion:false});
          }
          return issues;
        }""", [name, columns, rows])
        assert not result, (name, result)
    joints = json.loads((project / "frontend/src/components/joints.json").read_text())
    assert set(joints) == {"yappo", "fox", "bunny", "cat", "bear", "lumi"}
    for actor, rig in joints.items():
        assert rig["left"][0] < rig["head"][0] < rig["right"][0]
        assert rig["eyes"][1] < rig["mouth"][1] < rig["chest"][1]
        areas = p.evaluate("""async actor => {
            const img = new Image();
            img.src = '/mascots/' + actor + '-joints.webp';
            await img.decode();
            if (img.width !== 1536 || img.height !== 1536) return [];
            const canvas = document.createElement('canvas');
            canvas.width = canvas.height = 512;
            const ctx = canvas.getContext("2d", {willReadFrequently:true});
            return Array.from({length:9}, (_,i) => {
                ctx.clearRect(0,0,512,512);
                ctx.drawImage(img, (i%3)*512, Math.floor(i/3)*512,512,512,0,0,512,512);
                const data = ctx.getImageData(0,0,512,512).data;
                let area=0;
                for(let j=3;j<data.length;j+=4){
                    if (data[j]<128) continue;
                    const x=(j>>2)%512, y=j>>11;
                    if (x===0 || y===0 || x===511 || y===511) return -1;
                    area++;
                }
                return area;
            });
        }""", actor)
        assert len(areas) == 9 and min(areas) > 60, (actor, areas)
    print("PASS 54 joint passes, pivots, foreground and background")
    p.close()
    print("PASS 360 character frames and 30 wardrobe tiles, size, coverage, edges and catalog")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        check(browser)
        browser.close()
