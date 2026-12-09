#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""人工特征可测项探针（viho-x-post-style §16.5 第 1 步，2026-12-03 指定更新 #16）。

只测机器能数的部分：问号计数、句长分布、明显 AI 模板句式、AI 高频词、元指涉短语、单独成行的情绪标签行、感叹与碎句计数。
它不是人工特征分本身——H2/H3/H4/H5/H9/H10a/H10b 必须人逐项读原文打分（见 §16.4）。
探针 FAIL（问号命中、模板命中、AI 高频词）即 §16 第 6/7 维 0 分，整条返工；WARN 只说明数字不好看，
仍须人读出声、打分表过关才交付。#16：全篇 0 问号（中英文各 0 个“？”／“?”），H1 新阈值最长 ≥4×最短、短句 ≤8 字／≤5 词、长句 ≥30 字／≥20 词。
#17：§16 门槛 100 分（10 维全过）是打分规则，探针只测可数维；禁写词同步 §16.7 清嗓与总结腔（新增“事实上／说实话／总的来说／归根结底／一言以蔽之／标志着／奠定了基础／at the end of the day”）。
#18：禁写词与 H6 并表一致（新增“关键是／有趣的是／随着 AI 的快速发展／在当今社会／体现了价值／意义重大”）；新增 WARN 级疑似反问句检查（疑问代词＋感叹号，人工核对，不直接 FAIL，见 §15.3／§16.5）。
#19：新增串文内部编号 FAIL 检查（“1/5”、“第 2 则”式编号，见 §7.4／C7）；新增短句占比与超长句数报告（WARN 级，B 层逐条核，见 §6.1）。
#21：新增元指涉 FAIL 检查（“这篇报道／这篇新闻／这篇文章／整篇稿子／这篇帖子／点开／文末”一类，见 §6.4／C25–C28）与单独成行的情绪标签行 FAIL 检查（整行只是一个情绪词，如“冷笑。”，见 §6.4／C29；“憋屈。”不在表内，v3 不误伤；“Ridiculous.”是判断，不禁）。
#23：新增套话／空话 FAIL 检查（“干货满满”“一文讲透”一类，见 §13.3／§16 H6；与 H6 并表，不另立表）。
#24：新增说明书句式 FAIL 检查（“主要包括”“分为以下”“具体如下”一类，见 §13.3 读感核／§16 H6；与 H6 并表，不另立表）。
#25：新增教学开场套话 FAIL 检查（“今天教大家”一类，见 §7.1／C43；与 H6 套话表并表，不另立表）。教学检查（步骤可执行性、确认点、坑点位置、结尾验证）是 B 层人工检查，探针不测。
#26：新增加权字符 FAIL 检查（X 无蓝 V 上限 280：CJK／全角标点／emoji×2、链接 23、段间空行计入；只对短帖尺寸的稿件执行硬门，长文只报参考数，见 §6.3／C46）——#31 已撤：字数不设限，加权字符只报参考数，见 §6.3／C87。
#28：TEMPLATE_CN 加“需要强调的是”（FAIL，见 §16 H6 清嗓表）；新增 WARN 级搭台阶／没依据的“最”检查（“光是”“单看”“最怕”“最心疼”，只作 WARN，人工核对，见 §16.7／C63／C64）。其余 12 项不进探针，只作 B 层人工核（“先别”与 §7.2 界线句冲突，见 C59；“根因”是准确术语，见 C60）。
#30：H1 回到 B 层——H1 不达标由 FAIL 改回 WARN（见 §16.4 H1；短句占比仍只作 WARN，B 层逐条核）。句切分口径（只认 。！？ /.!?、小数点保护）留着，是量法修正。
#31：字数门全撤——频段与 280 加权字符上限一起撤，短贴文不设字数限制；weighted_len 只报参考数，不设 FAIL；短帖尺寸判定（is_short_sized）一并删掉，见 §6.3／C87。
#32：新增 WARN 级首句主语检查（第一句无主语、或主语只是代词“它／他／这／那”）与事实锚点计数 WARN（可识别的具体专名少于 2 个），只报 WARN，不设 FAIL（见 §6.1／§13.3／C94）；project URL 行已取消，不再跳过（见 C98）；探针仍不测讨论角度／价值／冷读／传闻属性等 B 层项（见 §13.2 探针盲区）。
#29：H1 节奏移入 A 层——句切分只认 。！？ /.!?（不按逗号／分号切分子句），H1 不达标由 WARN 改为 FAIL（见 §13.2／§16.4 H1；短句占比仍只作 WARN，B 层逐条核）。
#29 补：句切分保护数字间小数点（2.0、2.1-Pro 不切分）——盘古英文重写版实测 21 词长句被小数点切散致 H1 误 FAIL，数字间 . 不是句界。

用法：
    python3 scripts/human_probe.py posts.md
    python3 scripts/human_probe.py WA.md WB.md WC.md WD.md

输入：贴文 markdown，每条正文按段落分行；跳过标题行（# 开头）、空行。英文版同样测（句长按词数、模板按英文表述）。
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

# 明显 AI 模板（§16 H6）：出现即 FAIL。中文“不是……而是”只算同一句内同时出现。
TEMPLATE_CN = ["首先", "其次", "最后", "综上所述", "总而言之", "总的来说", "归根结底",
               "一言以蔽之", "值得注意的是", "需要强调的是", "事实上", "说实话", "关键是", "有趣的是",
               "随着 AI 的快速发展", "在当今社会", "标志着", "奠定了基础", "体现了价值",
               "意义重大", "让我们", "众所周知", "不难看出",
               "主要包括", "分为以下", "具体如下", "由以下几部分组成", "主要分为"]
TEMPLATE_EN = [r"\bnot\s+\w+\s+but\b", r"\bnot just\b", r"\bnot only\b",
               r"\bin conclusion\b", r"\bto sum up\b", r"\bin summary\b",
               r"\bit is worth noting\b",
               r"\bat the end of the day\b"]
# AI 高频词（§16 H7）：出现即 FAIL。
AI_WORDS_CN = ["赋能", "抓手", "闭环", "至关重要", "深入探讨", "深度赋能", "打造生态"]
AI_WORDS_EN = ["crucial", "pivotal", "delve", "showcase", "landscape",
               "tapestry", "underscore", "meticulous"]
# 套话／空话（§13.3／§16 H6，#23）：出现即 FAIL。与 H6 并表，不另立表。
# 只认完整短语——“干货”本身不禁（见 §4.1），禁的是“干货满满”这类空话；
# “保姆级”指“保姆级教程”一类自夸，不禁“保姆”一词。
CLICHE_CN = ["干货满满", "一文讲透", "一文读懂", "一文搞定", "保姆级", "手把手教你", "今天教大家",
             "全网最全", "史上最全", "建议收藏", "错过后悔", "这篇就够了",
             "从入门到精通", "吐血整理", "纯干货", "建议转发"]
CLICHE_EN = [r"\bthe ultimate guide\b", r"\beverything you need to know\b",
             r"\bgame[- ]changer\b"]
# 疑似反问句（§16.5 第 1 步，#18）：疑问代词＋感叹号——只作 WARN，人工核对，不直接 FAIL。
RHETORICAL_RE = re.compile(r"[^。！？；.!?;\n]*(?:谁|什么|凭什么|怎么|为何|为什么|哪)[^。！？；.!?;\n]*[！!]")
# 搭台阶与没依据的“最”（#28，见 §16.7／C63／C64）：只作 WARN，人工核对，不直接 FAIL。
WARN_PHRASES_CN = ["光是", "单看", "最怕", "最心疼"]
# 串文内部编号（§7.4／C7，#19）：'1/5'、'第 2 则'式编号——出现即 FAIL。'1. 2. 3.' 内容清单不算（见 C7）。
THREAD_NUM_RE = re.compile(r"(?<![\d/])\b[1-9]\s*/\s*[2-9]\b(?![\d/])|第\s*\d+\s*则")
# 元指涉（§6.4／C25–C28，#21）：指涉源材料／稿件自身／阅读过程的短语——出现即 FAIL。
# 只匹配完整短语，不单禁“新闻／报道／文章”——“新闻发布会”这类事件名不误伤。
META_REF_CN = ["这篇报道", "这篇新闻", "这篇文章", "这篇稿子", "这篇帖子", "这篇推文",
               "这篇报告", "这篇原文", "整篇稿子", "这条新闻", "这条报道", "这条帖子",
               "这条稿子", "据报道", "新闻里说", "点开", "文末"]
META_REF_CN_RE = re.compile(r"原文[里中说写提]")
META_REF_EN = [r"\bthis article\b", r"\bthis report\b", r"\bthis post\b", r"\bthis tweet\b",
               r"\bthe article says\b", r"\bscroll down\b", r"\brelated articles\b"]
# 单独成行的情绪标签（§6.4／C29，#21）：整行只是一个情绪词／表情词——出现即 FAIL。
# 只认整行精确匹配，不认行内出现——“我听完就一个感觉。憋屈。”不在此列，v3 不误伤；
# “Ridiculous.”是判断词，不在表内，不禁。
EMOTION_LABEL_CN = {"冷笑", "呵呵", "无语", "愤怒", "生气", "难受", "无奈", "绝望",
                    "心疼", "哼", "唉", "啧", "笑了", "哭了"}
EMOTION_LABEL_EN = {"cold laugh", "speechless", "sigh", "laughing", "eye roll", "facepalm"}

# 加权字符（§6.3／#26）：X 官方计数（twitter-text v3 配置）——权重 1：U+0000–U+10FF、
# U+2000–U+200D、U+2010–U+201F、U+2032–U+2037；其余默认权重 2（含 CJK、全角标点、emoji）；
# 每个链接算 23；emoji 序列（ZWJ 连接／肤色／VS16）整体算 2。文本先 NFC 归一化。
W1_RANGES = [(0x0000, 0x10FF), (0x2000, 0x200D), (0x2010, 0x201F), (0x2032, 0x2037)]
URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|io|ai|dev|app|co|me|xyz|gg|cc|tv|fm|ly|to|sh|cn|hk|us|uk|de|jp|kr)\b")
EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0x1F1E6, 0x1F1FF)]


def weighted_len(text: str) -> int:
    text = unicodedata.normalize("NFC", text)
    total = 23 * len(URL_RE.findall(text))
    text = URL_RE.sub("", text)
    i, n = 0, len(text)
    while i < n:
        cp = ord(text[i])
        if any(a <= cp <= b for a, b in EMOJI_RANGES):
            j = i + 1
            while j < n:
                c2 = ord(text[j])
                if c2 in (0x200D, 0xFE0F) or (0x1F3FB <= c2 <= 0x1F3FF) or any(
                        a <= c2 <= b for a, b in EMOJI_RANGES):
                    j += 1
                else:
                    break
            total += 2
            i = j
        else:
            total += 1 if any(a <= cp <= b for a, b in W1_RANGES) else 2
            i += 1
    return total


SENT_SPLIT = re.compile(r"[。！？.!?\n]+")
# 数字间的小数点不是句界（如 2.0、2.1-Pro）：先保护再切分，量完还原（#29 补）。


_DECIMAL_DOT = re.compile(r"(\d)\.(\d)")


def split_sentences(text: str) -> list[str]:
    protected = _DECIMAL_DOT.sub(lambda m: m.group(1) + "\x00" + m.group(2), text)
    parts = [p.strip().replace("\x00", ".") for p in SENT_SPLIT.split(protected) if p.strip()]
    # 英文按词数、中文按字数分别量；这里统一返回句子原文，长度另算
    return parts


def sent_len(s: str) -> int:
    # 含英文字母时按词数算，否则按字数算（空格不计）
    if re.search(r"[A-Za-z]", s):
        return len(s.split())
    return len(re.sub(r"\s+", "", s))


def probe_file(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    lines = [l for l in raw.splitlines()
             if l.strip() and not l.strip().startswith("#")]
    text = "\n".join(lines)
    # 加权字符（见 §6.3）：段间空行计入（换行符各 1）
    weighted_text = "\n".join(
        l for l in raw.splitlines()
        if not l.strip().startswith("#")).strip("\n")
    wlen = weighted_len(weighted_text)
    sents = split_sentences(text)
    lens = [sent_len(s) for s in sents]
    fails: list[str] = []
    warns: list[str] = []
    passes: list[str] = []

    # H1 节奏（#16 收紧）：最长句 >= 4x 最短句，且有 <=8 短句与 >=30 长句（英文按词数：<=5 / >=20）
    if lens:
        lo, hi = min(lens), max(lens)
        is_en = bool(re.search(r"[A-Za-z]", text))
        short_n, long_n = (5, 20) if is_en else (8, 30)
        has_short = any(n <= short_n for n in lens)
        has_long = any(n >= long_n for n in lens)
        ratio = hi / lo if lo else 0
        if ratio >= 4 and has_short and has_long:
            passes.append(f"H1 节奏：句长 {lo}–{hi}（{ratio:.1f}倍），有短句有长句")
        else:
            warns.append(f"H1 节奏偏平：句长 {lo}–{hi}（{ratio:.1f}倍），"
                         f"短句≤{short_n}：{'有' if has_short else '无'}、长句≥{long_n}：{'有' if has_long else '无'}"
                         f"（§16.4 H1：最长≥4×最短，且短长兼备，严格按句切分，B 层逐条核）")
        # 短句占比（#19，见 §6.1）：短句（中文 ≤20 字／英文 ≤12 词）占比、超长句（中文 ≥40 字／英文 ≥25 词）数
        # 只作 WARN——B 层逐条核（短帖与 Thread 每则执行，长文不执行，见 §13.3）
        share_n, super_n = (12, 25) if is_en else (20, 40)
        n_short = sum(1 for n in lens if n <= share_n)
        n_super = sum(1 for n in lens if n >= super_n)
        share = n_short / len(lens) if lens else 0
        if share >= 0.4 and n_super <= 1:
            passes.append(f"短句占比 {share:.0%}（短句 {n_short}/{len(lens)}，超长句 {n_super} 句）")
        else:
            warns.append(f"短句占比 {share:.0%}（短句 {n_short}/{len(lens)}，超长句 {n_super} 句）"
                         f"（#19：短帖短句占比 ≥40%、超长句最多一句，见 §6.1）")
    # 加权字符（#31）：字数门已撤——只报参考数，不设 FAIL（短帖与长文同口径，见 §6.3／C87）
    passes.append(f"参考：加权字符 {wlen}（字数不设限，见 §6.3／C87；无蓝 V 账号单帖仍按此口径计 280，超了发不出去是平台事实）")
    # 0 问号（#16）：任一“？”／“?”即 FAIL，H6 0 分
    q = text.count("？") + text.count("?")
    if q:
        fails.append(f"问号 {q} 个（§13.2／§16 H6：全篇 0 问号，任一问号即 FAIL）")
    else:
        passes.append("问号 0 个（全篇 0 问号，#16）")

    # 串文内部编号（#19）：出现即 FAIL
    tnums = THREAD_NUM_RE.findall(text)
    if tnums:
        fails.append("串文内部编号命中：" + "、".join(dict.fromkeys(tnums)) + "（§7.4／C7：正文内不许出现内部编号）")
    else:
        passes.append("无串文内部编号（§7.4）")

    # 元指涉（#21）：短语命中即 FAIL
    meta_hits: list[str] = []
    for w in META_REF_CN:
        n = text.count(w)
        if n:
            meta_hits.append(f"{w}×{n}")
    n_cn_re = len(META_REF_CN_RE.findall(text))
    if n_cn_re:
        meta_hits.append(f"原文[里中说写提]×{n_cn_re}")
    for pat in META_REF_EN:
        n = len(re.findall(pat, text, flags=re.I))
        if n:
            meta_hits.append(f"{pat}×{n}")
    if meta_hits:
        fails.append("元指涉命中：" + "、".join(meta_hits) + "（§6.4：正文只写事情本身，不写来源／稿件／阅读过程）")
    else:
        passes.append("无元指涉（§6.4）")

    # 单独成行的情绪标签（#21）：整行只是一个情绪词即 FAIL
    label_hits = []
    for l in lines:
        s = l.strip().strip("。！!？?.;,，")
        if s in EMOTION_LABEL_CN or s.lower() in EMOTION_LABEL_EN:
            label_hits.append(l.strip())
    if label_hits:
        fails.append("单独成行的情绪标签命中：" + "、".join(label_hits) + "（§6.4／C29：情绪只能由文字本身承载，标签行即 FAIL）")
    else:
        passes.append("无单独成行的情绪标签（§6.4）")

    # H6 模板：中文逐词 grep；“不是……而是”只算同一句
    hits: list[str] = []
    for w in TEMPLATE_CN:
        n = text.count(w)
        if n:
            hits.append(f"{w}×{n}")
    not_but = sum(1 for s in sents if "不是" in s and "而是" in s)
    if not_but:
        hits.append(f"不是……而是×{not_but}")
    for pat in TEMPLATE_EN:
        n = len(re.findall(pat, text, flags=re.I))
        if n:
            hits.append(f"{pat}×{n}")
    if hits:
        fails.append("H6 明显 AI 模板命中：" + "、".join(hits) + "（§16 硬门，整条 FAIL）")
    else:
        passes.append("H6 无明显 AI 模板命中")

    # 套话／空话（#23，见 §13.3／§16 H6）：命中即 FAIL
    cliche_hits: list[str] = []
    for w in CLICHE_CN:
        n = text.count(w)
        if n:
            cliche_hits.append(f"{w}×{n}")
    for pat in CLICHE_EN:
        n = len(re.findall(pat, text, flags=re.I))
        if n:
            cliche_hits.append(f"{pat}×{n}")
    if cliche_hits:
        fails.append("套话／空话命中：" + "、".join(cliche_hits) + "（§13.3／§16 H6：套话 0 次）")
    else:
        passes.append("无套话／空话（§13.3／§16 H6）")

    # H7 AI 高频词
    ai_hits: list[str] = []
    for w in AI_WORDS_CN:
        if w in text:
            ai_hits.append(f"{w}×{text.count(w)}")
    for w in AI_WORDS_EN:
        n = len(re.findall(rf"\b{w}\b", text, flags=re.I))
        if n:
            ai_hits.append(f"{w}×{n}")
    if ai_hits:
        fails.append("H7 AI 高频词命中：" + "、".join(ai_hits) + "（§16 H7 0 分）")
    else:
        passes.append("H7 无 AI 高频词")

    # 疑似反问句（#18）：疑问代词＋感叹号，只作 WARN，人工核对，不直接 FAIL
    rhet = [m.group(0).strip() for m in RHETORICAL_RE.finditer(text)]
    if rhet:
        warns.append("疑似反问句（疑问代词＋感叹号，人工核对，见 §15.3／H6）：" + "；".join(rhet))

    # 搭台阶与没依据的“最”（#28，见 §16.7／C63／C64）：只作 WARN，人工核对，不直接 FAIL。
    # “最心疼”只认行内出现；整行只有“心疼。”时仍按 EMOTION_LABEL_CN 的 FAIL 规则。
    warn_hits = []
    for w in WARN_PHRASES_CN:
        n = text.count(w)
        if n:
            warn_hits.append(f"{w}×{n}")
    if warn_hits:
        warns.append("搭台阶／没依据的“最”疑似命中（人工核对，见 §16.7／C63／C64）：" + "、".join(warn_hits))

    # 首句主语检查（#32，见 §6.1 事实锚点前置／§13.3 冷读四问）：第一句无主语、或主语只是代词
    # （它／他／这／那）时只作 WARN，逼写稿者在自检里写出“谁”的原文；不设 FAIL，避免误伤
    # （第一句是感受句／判断句、主语在第二句点名的，不属此列——人工核对）。
    if sents:
        _first = sents[0].strip()
        _first = re.sub(r"^(?:\d{4}年)?\d{1,2}月(?:\d{1,2}[日号])?[,，\s]*", "", _first)
        _first = re.sub(r"^(?:昨天|今天|刚才|刚刚|前天|上周|上个月)[,，\s]*", "", _first)
        _first = re.sub(r"^让\s*", "", _first)
        _pron_cn = ("它们", "他们", "她们", "这个", "那个", "这种", "那种",
                    "它", "他", "她", "这", "那", "其")
        _pron_en = {"it", "he", "she", "they", "this", "that",
                    "its", "his", "her", "their", "them"}
        _time_demo = ("这次", "这回", "那次", "那回")
        _hit_pron = False
        if _first and not _first.startswith(_time_demo):
            if re.search(r"[A-Za-z]", _first):
                _w0 = re.match(r"[A-Za-z]+", _first)
                if _w0 and _w0.group(0).lower() in _pron_en:
                    _hit_pron = True
            else:
                for _p in _pron_cn:
                    if _first.startswith(_p):
                        _hit_pron = True
                        break
        if _hit_pron:
            warns.append("首句主语未点名（第一句主语只是代词，请在自检里写出‘谁’的原文，见 §6.1 事实锚点前置／§13.3 冷读四问）"
                         f"：{sents[0][:40]}")
    # 事实锚点计数（#32，见 §6.1 事实密度）：正文里可识别的具体专名（带单位的数字、大写英文专名、引号内专名）
    # 少于 2 个时只作 WARN；不设 FAIL。
    _unit_pat = re.compile(r"\d+(?:\.\d+)?\s*(?:万|亿|%|％|美元|元|公里|小时|天|年|月|日|号|GB|MB|TB|km|miles|hrs|hours|days|years)")
    _n_units = len(_unit_pat.findall(text))
    _n_caps = len([w for w in re.findall(r"[A-Z][a-zA-Z0-9.\-]*", text) if w != "I"])
    _n_quoted = len(re.findall(r"[“「][^”」]{1,12}[”」]", text))
    _n_anchors = _n_units + _n_caps + _n_quoted
    if _n_anchors < 2:
        warns.append(f"事实锚点不足 2 个（实测 {_n_anchors} 个：带单位数字 {_n_units}、大写专名 {_n_caps}、引号专名 {_n_quoted}；见 §6.1 事实密度）")
    # 参考数：感叹号、碎句（≤6 字／词的句子）、“我”出现次数——只作参考，不直接判分
    bangs = text.count("！") + text.count("!")
    frags = sum(1 for n in lens if n <= 6)
    wo = text.count("我") + len(re.findall(r"\bI\b", text))
    warns.append(f"参考：感叹号 {bangs} 个、碎句≤6共 {frags} 句、“我” {wo} 处"
                 f"（碎句、感叹、重复每批各≤2 次，见 §16.3）")
    return {"file": str(path), "fails": fails, "warns": warns, "passes": passes,
            "sentences": len(sents)}


def main() -> None:
    files = [Path(a) for a in sys.argv[1:]]
    if not files:
        print("用法：python3 scripts/human_probe.py posts.md [更多文件]")
        sys.exit(2)
    total_fail = 0
    for f in files:
        if not f.exists():
            print(f"[FAIL] 文件不存在：{f}")
            total_fail += 1
            continue
        r = probe_file(f)
        print("=" * 70)
        print(f"{r['file']}（{r['sentences']} 句）")
        for x in r["fails"]:
            print("[FAIL]", x)
        for x in r["warns"]:
            print("[WARN]", x)
        for x in r["passes"]:
            print("[PASS]", x)
        total_fail += len(r["fails"])
    print("=" * 70)
    print(f"结论：FAIL {total_fail}（FAIL>0 即返工（A 层 FAIL 或 §16 任一维 0 分））")
    sys.exit(1 if total_fail else 0)


if __name__ == "__main__":
    main()
