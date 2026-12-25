"""Home genérica no layout de grade editorial (referência estrutural: exame.com, reconstruída nos templates do portal).
Ordem: bloco principal em 3 colunas (manchetes com chamadas à esquerda, destaque com foto ao centro, lista à direita),
faixa de 4 cards com foto, destaque secundário + "Últimas notícias", "Mais recentes" numeradas, blocos por editoria,
atalhos de dados (config.menu.barra) e FAQ (config.home_faqs). Sem JS: o carrossel da referência vira um destaque fixo."""
from .site import E

def _chapeu(S, p):
    return f'<span class="chapeu"><a href="/{p["editoria"]}/">{E(S.EDS[p["editoria"]]["nome"])}</a></span>'

def _bolas(S, p, posts, n=2):
    rel = [q for q in posts if q["editoria"] == p["editoria"] and q["url"] != p["url"]][:n]
    if not rel: return ""
    return '<ul class="bolas">' + "".join(f'<li><a href="{q["url"]}">{E(q["titulo"])}</a></li>' for q in rel) + "</ul>"

def _manchete(S, p, posts, tag="h3", cls="mn"):
    return (f'<article class="{cls}">{_chapeu(S, p)}<{tag}><a href="{p["url"]}">{E(p["titulo"])}</a></{tag}>'
            + (f'<p class="linha">{E(p["resumo"])}</p>' if p.get("resumo") and cls != "mn" else "") + _bolas(S, p, posts) + "</article>")

def _card_foto(S, p, img, tag="h3", cls="cf"):
    return (f'<article class="{cls}"><a class="cf-img" href="{p["url"]}" tabindex="-1" aria-hidden="true">{img(p, sizes="(max-width: 860px) 40vw, 300px")}</a>'
            f'<div class="cf-txt">{_chapeu(S, p)}<{tag}><a href="{p["url"]}">{E(p["titulo"])}</a></{tag}></div></article>')

def build(S, posts, card, sec, img, extra_html=""):
    c = S.CFG; body = f'<h1 class="sr-only">{E(c["site_name"])}: {E(c["tagline"])}</h1>'
    usados = set()
    def take(lst):
        for p in lst: usados.add(p["url"])
        return lst
    if posts:
        m = posts[0]; take([m])
        esq = take(posts[1:3]); dire = take(posts[3:7])
        centro = (f'<article class="xh-destaque"><a class="xd-img" href="{m["url"]}" tabindex="-1" aria-hidden="true">{img(m, sizes="(max-width: 860px) 100vw, 600px", priority=True)}</a>'
                  f'<h2><a href="{m["url"]}">{E(m["titulo"])}</a></h2>' + (f'<p class="xd-linha">{E(m["resumo"])}</p>' if m.get("resumo") else "") + "</article>")
        body += ('<section class="xh" aria-label="Destaques"><div class="xh-esq">' + "".join(_manchete(S, p, posts, "h2", "mn mn-g") for p in esq) + '</div>'
                 '<div class="xh-centro">' + centro + '</div>'
                 '<div class="xh-dir">' + "".join(f'<article class="mn mn-p">{_chapeu(S, p)}<h3><a href="{p["url"]}">{E(p["titulo"])}</a></h3></article>' for p in dire) + "</div></section>")
        resto = [p for p in posts if p["url"] not in usados]
        faixa = take(resto[:4])
        if faixa: body += '<section class="fx4" aria-label="Mais destaques">' + "".join(_card_foto(S, p, img) for p in faixa) + "</section>"
        resto = [p for p in posts if p["url"] not in usados]
        if resto:
            d2 = take(resto[:1])[0]; ult = take(resto[1:9])
            esqd = (f'<article class="d2"><div class="d2-txt">{_chapeu(S, d2)}<h2><a href="{d2["url"]}">{E(d2["titulo"])}</a></h2>'
                    + (f'<p class="linha">{E(d2["resumo"])}</p>' if d2.get("resumo") else "") + _bolas(S, d2, posts, 3) + "</div>"
                    f'<a class="d2-img" href="{d2["url"]}" tabindex="-1" aria-hidden="true">{img(d2, sizes="(max-width: 860px) 100vw, 420px")}</a></article>')
            lat = ('<aside class="ultimas"><h2 class="tt-sec">Últimas notícias</h2>' + "".join(
                f'<article class="ul">{_chapeu(S, p)}<h3><a href="{p["url"]}">{E(p["titulo"])}</a></h3></article>' for p in ult) + "</aside>") if ult else ""
            body += f'<section class="duo">{esqd}{lat}</section>'
        rec = posts[:6]
        if rec:
            body += ('<section class="maisrec"><h2 class="tt-sec">Mais recentes</h2><ol class="mr-lista">' + "".join(
                f'<li><span class="mr-n" aria-hidden="true">{i:02d}</span><h3><a href="{p["url"]}">{E(p["titulo"])}</a></h3></li>' for i, p in enumerate(rec, 1)) + "</ol></section>")
    body += extra_html
    for s, e in S.EDS.items():
        ps = [p for p in posts if p["editoria"] == s][:4]
        if ps: body += (f'<section class="blk ed-blk"><h2 class="tt-sec"><a href="/{s}/">{E(e["nome"])}</a></h2><div class="fx4">'
                        + "".join(_card_foto(S, p, img) for p in ps) + "</div></section>")
    barra = (c.get("menu") or {}).get("barra", []) + (c.get("menu") or {}).get("referencia", [])
    if barra: body += '<section class="blk refbox"><h2 class="tt-sec">Dados e ferramentas</h2><div class="chips">' + "".join(f'<a class="chip" href="{u}">{E(n)}</a>' for n, u in barra) + "</div></section>"
    faqs = [(x["p"], x["r"]) for x in c.get("home_faqs", [])]
    S.write("/", S.page(c.get("home_titulo", f"{c['site_name']}: {c['tagline']}"), c.get("descricao", c["tagline"]), "/", body, faqs=faqs,
                        jsonld=S.itemlist([(p["titulo"], p["url"]) for p in posts[:20]])), lastmod=posts[0]["data"].date().isoformat() if posts else None)
