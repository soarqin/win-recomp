"""Write a private local viewer beside the reference screenshots."""
import csv
from html import escape
from pathlib import Path
import re
import sys

LABELS = {
    "lang": "语言选择", "herald": "使者动画", "notice": "光盘提示", "menu": "主菜单",
    "world": "世界大小", "difficulty": "难度", "opponents": "对手数量", "barbarians": "野蛮人",
    "rules": "游戏规则", "gender": "性别", "tribe": "文明选择", "leader": "领袖姓名", "style": "城市风格",
}


def write(folder):
    with (folder / "comparison.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if [row["frame"] for row in rows] != list(LABELS):
        raise ValueError("Unexpected reference frames")
    count = sum(int(row["pixels"]) for row in rows)
    diff = sum(int(row["different_rgb"]) for row in rows)
    doc = [f"""<!doctype html>
<html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:">
<title>文明 II · 原版与静态编译版对比</title>
<style>
body{{margin:auto;padding:2rem 4vw;max-width:1160px;font:16px/1.65 'Microsoft YaHei',sans-serif;
background:#101c20;color:#e6ebdf}}h1{{font-size:clamp(22px,4vw,34px);margin:0}}p,figcaption{{color:#b6cbc6}}
strong{{color:#95e2cd}}nav{{display:flex;gap:.45rem;flex-wrap:wrap}}
a{{color:#a4ded2;text-decoration:none}}nav a,label{{padding:.3em .65em;border:1px solid #386060;border-radius:4px}}
section{{border-top:1px solid #365053;margin:1.6rem 0;padding-top:.7em}}h2{{font-size:19px;margin:.4rem 0}}
h2 small{{color:#b6cbc6;font-size:14px;font-weight:400}}label{{cursor:pointer;display:inline-block;margin:.5rem .3rem .5rem 0}}
input{{position:absolute;opacity:0}}input:checked+label{{color:#102a2a;background:#95e2cd}}
input:focus-visible+label,a:focus-visible{{outline:3px solid #fff}}
.pair{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;align-items:center}}
figure{{text-align:center;margin:0;padding:1em 0;background:#0a1419}}
img{{vertical-align:middle;max-width:100%;height:auto}}
.single:checked~.pair{{display:block}}.original:checked~.pair .port,.compiled:checked~.pair .ref{{display:none}}
.delta:checked~.pair{{display:grid;grid-template-columns:1fr;isolation:isolate;background:black}}
.delta:checked~.pair figure{{grid-area:1/1;background:black}}
.delta:checked~.pair .port{{mix-blend-mode:difference}}
.delta:checked~.pair figcaption{{display:none}}
@media(max-width:720px){{.pair{{grid-template-columns:1fr}}}}
</style>
<header id="top"><h1>文明 II · 原版与静态编译版</h1>
<p>共 <strong>{len(rows)}</strong> 个窗口，逐像素核对 <strong>{count:,}</strong> 个 RGB 像素，差异 <strong>{diff:,}</strong> 个。</p>
<p>原版运行于 winevdm。选择“差异”可叠加查看，黑色表示相同。统计值来自原始位图。
此页只读取本地测试文件，请勿分发。</p></header><nav>"""]
    doc.extend(f'<a href="#{key}">{name}</a>' for key, name in LABELS.items())
    doc.append('</nav>')
    for i, row in enumerate(rows, 1):
        key, port = row["frame"], row["port"]
        if not re.fullmatch(r"run-[a-z0-9_-]+", port):
            raise ValueError("Invalid local run ID")
        files = (folder / (key + ".bmp"), folder.parent / port / (key + ".bmp"))
        if not all(p.is_file() for p in files):
            raise FileNotFoundError(key)
        doc.append(f'<section id="{key}"><h2>{i:02d}　{LABELS[key]}　<small>{escape(row["size"])} · '
                   f'差异 {int(row["different_rgb"]):,} 像素　<a href="#top">回到顶部</a></small></h2>')
        for mode, label in (("both", "并排"), ("original", "原版"), ("compiled", "静态编译版"), ("delta", "差异")):
            state = ' checked' if mode == 'both' else ''
            css = 'single ' if mode != 'both' else ''
            doc.append(f'<input type="radio" class="{css}{mode}" name="{key}" id="{key}-{mode}"{state}>'
                       f'<label for="{key}-{mode}">{label}</label>')
        doc.append(f"""<div class="pair">
<figure class="ref"><img src="{key}.bmp" alt="原版{LABELS[key]}"><figcaption>原版 · winevdm</figcaption></figure>
<figure class="port"><img src="../{port}/{key}.bmp" alt="静态编译版{LABELS[key]}"><figcaption>静态编译版</figcaption></figure>
</div></section>""")
    doc.append("</html>")
    (folder / "index.html").write_text("\n".join(doc), encoding="utf-8")
    print(f"Private comparison gallery: {folder / 'index.html'}")


if __name__ == "__main__":
    write(Path(sys.argv[1]))
