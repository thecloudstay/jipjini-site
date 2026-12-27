# -*- coding: utf-8 -*-
"""주택형 이름 표기 규칙 한 벌 (2026-12-27). assets/aptsearch.js 의 JJUnit 과 같은 규칙이니 고치면 두 곳을 같이 고친다.
   이름 숫자는 공급면적(㎡)이라(전용 84.95㎡ 가 「114」) 고객이 아는 「84㎡」 「34평」 을 늘 함께 적는다.
     규칙: 「이름 · 전용 ○㎡ · 공급 약 ○평」. 평은 언제나 공급면적 기준(이름 숫자 ÷ 3.3058)이고 앞에 「공급」을 붙인다. 전용은 ㎡ 로만 적는다.
     이름 숫자가 전용의 1.1~1.7배가 아니면(이름이 전용 기준이거나 오피스텔 계약면적) 평을 적지 않는다."""
import re


def py(t):
    m = re.match(r'\d+(?:\.\d+)?', str(t.get('이름') or '')); n = float(m.group()) if m else 0; e = float(t.get('전용') or 0)
    return int(n / 3.3058 + .5) if e and e * 1.1 <= n < e * 1.7 else 0


def area(t):
    return ('%.2f' % float(t.get('전용') or 0)).rstrip('0').rstrip('.')


def sub(t):
    p = py(t); return (f'전용 {area(t)}㎡' if t.get('전용') else '') + (f' · 공급 약 {p}평' if p else '')


def label(t):
    s = sub(t); return str(t.get('이름') or '') + (f' · {s}' if s else '')


def paren(t):
    """제목·설명처럼 글 안에 넣는 꼴: 114(전용 84.95㎡, 공급 약 34평)"""
    s = sub(t).replace(' · ', ', '); return str(t.get('이름') or '') + (f'({s})' if s else '')


def small(t):
    """좁은 칸에서 두 줄로 나뉘는 꼴. 이름 뒤에 붙인다"""
    if not t.get('전용'): return ''
    p = py(t); return f'<small class="ua"><span>전용 {area(t)}㎡</span>' + (f'<i> · </i><span>공급 약 {p}평</span>' if p else '') + '</small>'
