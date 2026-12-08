# -*- coding: utf-8 -*-
import sys, zipfile, re
sys.stdout.reconfigure(encoding='utf-8')
path = r"D:\简历.docx"
z = zipfile.ZipFile(path)
xml = z.read("word/document.xml").decode("utf-8")
# 按段落拆分
paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
print("总段落数(粗):", len(paras))
for i, p in enumerate(paras):
    texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S)
    txt = "".join(texts)
    # 去空格显示
    print(f"[{i}] {txt}")
