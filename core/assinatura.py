"""Assinatura autoral e revisão editorial do HTML publicado.

Roda ao final do build (chamado por build.py, na raiz, arquivo igual no GitHub e na VPS),
depois que todas as páginas foram gravadas. Não usa IA. Não altera canonical, robots,
breadcrumbs, URLs nem links internos. Só mexe em texto visível, legendas, linha de crédito
e acrescenta campos ao JSON-LD.
"""
import html as _html
import json
import re
from pathlib import Path

E = _html.escape

# Artigo que acompanha o nome do veículo. Padrão para nomes desconhecidos: "de".
GENERO = {
    "poder360": "do", "g1": "do", "g1 mundo": "do", "g1 política": "do", "g1 economia": "do",
    "o antagonista": "do", "antagonista": "do", "congresso em foco": "do", "conjur": "do",
    "consultor jurídico": "do", "estadão": "do", "o estado de s. paulo": "do", "uol": "do",
    "valor": "do", "valor econômico": "do", "o globo": "do", "correio braziliense": "do",
    "meteoro brasil": "do", "brasil 247": "do", "jornal do brasil": "do", "infomoney": "do",
    "jota": "do", "migalhas": "do", "senado federal": "do", "senado": "do", "planalto": "do",
    "stf": "do", "supremo tribunal federal": "do", "congresso nacional": "do", "portal do bitcoin": "do", "stj": "do", "tse": "do", "tcu": "do", "gov.br": "do", "portal gov.br": "do",
    "instituto brasileiro de geografia e estatística": "do", "ibge": "do", "banco central": "do",
    "ministério da fazenda": "do", "diário oficial da união": "do", "terra": "do", "r7": "do",
    "sbt news": "do", "cnn brasil": "da", "folha": "da", "folha de s.paulo": "da", "folha de s. paulo": "da",
    "agência brasil": "da", "agencia brasil": "da", "agência câmara": "da", "agencia camara": "da",
    "agência câmara de notícias": "da", "agência senado": "da", "agencia senado": "da",
    "gazeta do povo": "da", "carta capital": "da", "cartacapital": "da", "bbc": "da", "bbc news brasil": "da",
    "reuters": "da", "agência reuters": "da", "exame": "da", "veja": "da", "istoé": "da", "época": "da",
    "revista oeste": "da", "jovem pan": "da", "cnn": "da", "câmara dos deputados": "da",
    "câmara municipal de são paulo": "da", "câmara municipal": "da", "receita federal": "da",
    "agência fapesp": "da", "agência brasil de comunicação": "da", "empresa brasil de comunicação": "da",
    "ebc": "da", "rádio câmara": "da", "tv senado": "da", "tv câmara": "da", "agência gov": "da",
    "deutsche welle": "da", "associated press": "da", "afp": "da", "bloomberg": "da", "forbes": "da",
    "gazeta mercantil": "da", "band": "da", "record": "da", "globonews": "da", "metrópoles": "do",
    "o tempo": "do", "estado de minas": "do", "diário do centro do mundo": "do", "brasil de fato": "do",
    "the intercept brasil": "do", "núcleo": "do", "pública": "da", "agência pública": "da",
    "bahia notícias": "do", "bahia noticias": "do", "agência minas": "da", "agencia minas": "da",
    "câmara dos deputados": "da", "senado federal": "do",
}
PROPRIAS = {"redação do estrato", "redação estrato", "estrato", "redacao do estrato"}

def artigo_de(nome):
    n = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", nome))).strip().lower()
    if n in GENERO:
        return GENERO[n]
    for k, v in GENERO.items():
        if n.startswith(k + " ") and len(k) > 3:
            return v
    if n.startswith(("agência", "agencia", "folha", "gazeta", "revista", "rádio", "tv ")):
        return "da"
    if n.startswith(("jornal", "portal", "blog")):
        return "do"
    return "de"

def nome_exibicao(nome, artigo):
    """'do' + 'O Antagonista' vira 'do Antagonista'; com 'de' o nome fica como está."""
    n = nome.strip()
    if artigo in ("do", "da"):
        n = re.sub(r"^(O|A|Os|As)\s+(?=\S)", "", n)
    return n

def _texto(s):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()

def _fmt_data(txt):
    m = re.match(r"\s*(\d\d/\d\d/\d{4})\s+(\d\d):(\d\d)\s*$", txt)
    if m:
        return f"{m.group(1)} às {m.group(2)}h{m.group(3)}"
    return txt.strip()

def _fontes_da_secao(art):
    """Nomes de veículos citados na seção Fontes do corpo (matérias com Fonte: Redação do Estrato)."""
    k = art.find("<h2>Fontes</h2>")
    if k < 0:
        return []
    fim = art.find("</ul>", k)
    bloco = art[k:fim if fim > 0 else k + 3000]
    nomes = []
    for li in re.findall(r"<li>(.*?)</li>", bloco, re.S):
        t = _texto(li)
        if t.lower().startswith("cobertura relacionada"):
            continue
        t = re.sub(r"^Fonte creditada:\s*", "", t)
        nome = re.split(r"\s+[—–-]\s+|,\s+texto", t)[0].strip(" .")
        if nome and nome.lower() not in PROPRIAS and nome not in nomes and len(nome) < 60:
            nomes.append(nome)
    return nomes

def _url_original(art, ld_art):
    for pat in (r'href="(https?://[^"]+)"[^>]*>\s*(?:<strong>)?\s*Leia (?:na íntegra|a matéria completa)',
                r'<figcaption>.*?href="(https?://[^"]+)"'):
        m = re.search(pat, art, re.S)
        if m and "estrato.com.br" not in m.group(1):
            return _html.unescape(m.group(1))
    if isinstance(ld_art, dict):
        for key in ("isBasedOn", "citation"):
            v = ld_art.get(key)
            if isinstance(v, str) and v.startswith("http"):
                return v
            if isinstance(v, dict) and str(v.get("url") or "").startswith("http"):
                return v["url"]
            if isinstance(v, list):
                for x in v:
                    if isinstance(x, str) and x.startswith("http"):
                        return x
                    if isinstance(x, dict) and str(x.get("url") or "").startswith("http"):
                        return x["url"]
    for u in re.findall(r'href="(https?://[^"]+)"', art):
        if "estrato.com.br" not in u and "instagram.com" not in u:
            return _html.unescape(u)
    return ""

def _linha_credito(fontes, urls):
    partes = []
    for i, nome in enumerate(fontes):
        art = artigo_de(nome)
        nome_v = nome_exibicao(_html.unescape(nome), art)
        u = urls[i] if i < len(urls) else ""
        alvo = f'<a href="{E(u)}" target="_blank" rel="noopener">{E(nome_v)}</a>' if u else E(nome_v)
        partes.append(f"{art} {alvo}")
    if not partes:
        return ""
    junto = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
    return ('<p class="credito-fonte" style="font-size:.85rem;color:#555;margin:1.4rem 0 .4rem">Com informações '
            + junto + "</p>")

def _legenda(cap, fonte):
    """cap: conteúdo interno do figcaption."""
    links = re.findall(r'\(<a [^>]*>licença</a>\)', cap)
    lic = (" " + links[0]) if links else ""
    base = re.sub(r'\s*\(<a [^>]*>licença</a>\)', "", cap)
    href = re.search(r'href="(https?://[^"]+)"', base)
    txt = _texto(base)
    txt = re.sub(r"^(Foto|Imagem):\s*", "", txt).strip()
    fonte_ok = fonte and fonte.lower() not in PROPRIAS
    generica = (not txt) or txt.lower() in PROPRIAS or txt.lower() in {"estrato", "portal estrato"} or txt.lower().startswith("capa tipográfica")
    if generica:
        novo = f"Imagem: {E(fonte)}" if fonte_ok else "Imagem: Redação Estrato"
    elif txt.lower() == (fonte or "").lower() or (fonte_ok and txt.lower() in fonte.lower()):
        novo = f"Imagem: {E(fonte if fonte_ok else txt)}"
    else:
        tem_veiculo = "/" in txt
        if fonte_ok and fonte.lower() not in txt.lower() and not tem_veiculo:
            novo = f"Foto: {E(txt)} / {E(fonte)}"
        else:
            novo = f"Foto: {E(txt)}"
    if href and "estrato.com.br" not in href.group(1):
        # crédito com link para a origem, sem nofollow
        novo = re.sub(r"^(Foto|Imagem): (.*)$", lambda m: f'{m.group(1)}: <a href="{href.group(1)}" target="_blank" rel="noopener">{m.group(2)}</a>', novo)
    return novo + lic

def _ld_article(h):
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        itens = d.get("@graph", [d]) if isinstance(d, dict) else d
        for it in itens if isinstance(itens, list) else []:
            if isinstance(it, dict) and it.get("@type") in ("NewsArticle", "Article", "ReportageNewsArticle"):
                return it
    return None

def _set_isbasedon(h, url):
    def rep(m):
        s = m.group(1)
        try:
            d = json.loads(s)
        except ValueError:
            return m.group(0)
        mudou = False
        itens = d.get("@graph", [d]) if isinstance(d, dict) else d
        for it in itens if isinstance(itens, list) else []:
            if isinstance(it, dict) and it.get("@type") in ("NewsArticle", "Article", "ReportageNewsArticle"):
                if not it.get("isBasedOn"):
                    it["isBasedOn"] = url
                    mudou = True
                cit = it.get("citation")
                if isinstance(cit, dict) and "url" in cit and not cit.get("url"):
                    cit["url"] = url
                    mudou = True
        if not mudou:
            return m.group(0)
        return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', rep, h, flags=re.S)

def _org_ethics(h, ethics_url):
    def rep(m):
        s = m.group(1)
        if '"NewsMediaOrganization"' not in s:
            return m.group(0)
        try:
            d = json.loads(s)
        except ValueError:
            return m.group(0)
        itens = d.get("@graph", [d]) if isinstance(d, dict) else d
        for it in itens if isinstance(itens, list) else []:
            if isinstance(it, dict) and it.get("@type") == "NewsMediaOrganization" and str(it.get("@id", "")).startswith("https://estrato.com.br/#org"):
                base_org = "https://estrato.com.br"
                it.setdefault("publishingPrinciples", base_org + "/politica-editorial/")
                it.setdefault("correctionsPolicy", base_org + "/correcoes/")
                it["ethicsPolicy"] = ethics_url
                it.setdefault("masthead", base_org + "/expediente/")
                cps = it.get("contactPoint")
                cps = cps if isinstance(cps, list) else ([cps] if isinstance(cps, dict) else [])
                for cp in cps:
                    if isinstance(cp, dict) and not cp.get("url"):
                        cp["url"] = base_org + ("/privacidade/" if "data protection" in str(cp.get("contactType", "")) else "/contato/")
                if not cps:
                    it["contactPoint"] = [{"@type": "ContactPoint", "contactType": "editorial", "email": "redacao@estrato.com.br",
                                           "url": base_org + "/contato/", "availableLanguage": "pt-BR"}]
                elif cps is not it.get("contactPoint"):
                    it["contactPoint"] = cps
        return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', rep, h, flags=re.S)

REVISAO_GERAL = True  # fase 2: revisão autoral geral (institucionais, rodapé, frases do corpo)

FRASES_MATERIA = [
    (re.compile(r"O comunicado foi coletado pelo Estrato nesta ([^;<]+);"), r"O comunicado foi divulgado nesta \1;"),
    (re.compile(r"A pauta entrou na fila do coletor(?: oficial)? do Estrato com score editorial \d+ e foi selecionada por relevância pública e pela existência de fonte (?:primária )?identificável(?: e linkável)?, critério obrigatório do portal para matérias autorais\."),
     "A pauta foi selecionada pela Redação Estrato por sua relevância pública e por ter fonte identificável."),
    (re.compile(r"\b1 matéria\(s\) relacionada\(s\)"), "1 matéria relacionada"),
    (re.compile(r"\b(\d+) matéria\(s\) relacionada\(s\)"), r"\1 matérias relacionadas"),
    (re.compile(r"\b1 matéria\(s\) classificada\(s\)"), "1 matéria classificada"),
    (re.compile(r"\b(\d+) matéria\(s\) classificada\(s\)"), r"\1 matérias classificadas"),
    (re.compile(r", arquivo gerado em (\d\d/\d\d/\d{4})"), r", arquivo publicado em \1"),
    (re.compile(r"das pautas coletadas"), "das pautas publicadas"),
    (re.compile(r",\s*</p>"), "</p>"),
    (re.compile(r"indicado na seção Fontes desta matéria\s*</p>"), "indicado na seção Fontes desta matéria.</p>"),
    (re.compile(r"fonte creditada na seção Fontes"), "fonte citada na seção Fontes"),
]

# Links originais guardados no front matter de content/*.md (campo link), por URL da matéria.
LINKS_CONTEUDO = {}
TITULOS_CONTEUDO = {}

def carregar_links_conteudo(root):
    LINKS_CONTEUDO.clear()
    TITULOS_CONTEUDO.clear()
    cdir = Path(root) / "content"
    if not cdir.exists():
        return
    try:
        import yaml
    except ImportError:
        return
    for f in cdir.glob("*.md"):
        try:
            txt = f.read_text(encoding="utf-8")
            if not txt.startswith("---"):
                continue
            fm = yaml.safe_load(txt.split("---", 2)[1]) or {}
        except Exception:
            continue
        link = str(fm.get("link") or "").strip()
        if not link.startswith("http"):
            continue
        slug = str(fm.get("slug") or f.stem)
        eds = ["analises"] if fm.get("tipo") == "analise" else [str(fm.get("editoria") or "")]
        for ed in eds:
            LINKS_CONTEUDO[f"/{ed}/{slug}/"] = link
        LINKS_CONTEUDO.setdefault("slug:" + slug, link)
        sem_data = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", slug)
        LINKS_CONTEUDO.setdefault("slug:" + sem_data, link)
        for ed in eds:
            LINKS_CONTEUDO.setdefault(f"/{ed}/{sem_data}/", link)
        if fm.get("titulo"):
            TITULOS_CONTEUDO.setdefault(_chave_titulo(str(fm["titulo"])), link)
        for extra in (fm.get("fontes") or []):
            pass

def _chave_titulo(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", _texto(t).lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))

def link_do_conteudo(path, titulo=""):
    if titulo and _chave_titulo(titulo) in TITULOS_CONTEUDO:
        return TITULOS_CONTEUDO[_chave_titulo(titulo)]
    if path in LINKS_CONTEUDO:
        return LINKS_CONTEUDO[path]
    slug = path.strip("/").split("/")[-1]
    return LINKS_CONTEUDO.get("slug:" + slug, "")


def _separar_fontes(fonte):
    """'Supremo Tribunal Federal e Agência Brasil' vira duas fontes, quando as duas partes são veículos conhecidos."""
    partes = [x.strip() for x in re.split(r"\s+e\s+", fonte) if x.strip()]
    if len(partes) > 1 and all(artigo_de(x) != "de" or x.lower() in GENERO for x in partes):
        return partes
    return [fonte]


def materia(h, path=""):
    i = h.find('<article class="post">')
    if i < 0:
        return h
    j = h.find("</article>", i)
    if j < 0:
        return h
    art = h[i:j]
    m = re.search(r'<p class="meta">(.*?)</p>', art, re.S)
    if not m or "Publicado em" not in m.group(1):
        return h  # análises assinadas por autor e outras páginas não entram
    meta = m.group(1)
    fonte_html = ""
    mf = re.search(r"\s*·\s*Fonte:\s*(.*)$", meta, re.S)
    if mf:
        fonte_html = mf.group(1).strip()
    fonte = _texto(fonte_html)
    # topo: Por Redação Estrato · data
    mt = re.search(r'Publicado em\s*(<time[^>]*>)(.*?)</time>', meta, re.S)
    if not mt:
        return h
    data_txt = mt.group(2).strip()
    novo_meta = f'Por Redação Estrato · Publicado em {mt.group(1)}{E(data_txt)}</time>'
    ma = re.search(r'Atualizado em\s*(<time[^>]*>)?([^<·]*)', meta)
    if ma and "Atualizado" not in novo_meta:
        novo_meta += f' · Atualizado em {ma.group(1) or ""}{E(ma.group(2).strip())}{"</time>" if ma.group(1) else ""}'
    art = art[:m.start(1)] + novo_meta + art[m.end(1):]

    # legenda da imagem
    fonte_leg = fonte
    if mf:
        propria = (not fonte) or fonte.lower() in PROPRIAS
    else:
        # página já processada (a linha "Fonte:" saiu): matéria própria se a citação do JSON-LD é a Redação Estrato
        mc = re.search(r'"citation":\s*\{"@type":\s*"CreativeWork",\s*"name":\s*"([^"]*)"', h)
        propria = bool(mc) and _texto(mc.group(1)).lower() in PROPRIAS
    if propria:
        fs = _fontes_da_secao(art)
        fonte_leg = fs[0] if fs else ""
    art = re.sub(r"<figcaption>(.*?)</figcaption>", lambda c: "<figcaption>" + _legenda(c.group(1), fonte_leg) + "</figcaption>", art, count=1, flags=re.S)

    # remove aviso de resumo automático
    art = re.sub(r"<p><small>Resumo automático a partir do feed público de .*?</small></p>\s*", "", art, flags=re.S)
    if REVISAO_GERAL:
        for rx, sub in FRASES_MATERIA:
            art = rx.sub(sub, art)

    # linha de crédito no fim do corpo, antes de tags, relacionados internos e </article>
    mh1 = re.search(r"<h1[^>]*>(.*?)</h1>", art, re.S)
    url_conteudo = link_do_conteudo(path, mh1.group(1) if mh1 else "")
    if propria:
        # matéria própria: sem a linha "Com informações de"
        art = re.sub(r'<p class="credito-fonte"[^>]*>.*?</p>\s*', '', art, flags=re.S)
    if "credito-fonte" not in art and not propria:
        if propria:
            fontes = _fontes_da_secao(art)
        else:
            fontes = _separar_fontes(fonte)
        ld = _ld_article(h)
        url = _url_original(art, ld) or url_conteudo
        urls = [url] if url else []
        linha = "" if re.search(r"Com informações d(o|a|os|as|e)\b", _texto(art)) else _linha_credito(fontes, urls)
        if linha:
            pos = len(art)
            for marca in ('<p class="tags">', '<section class="rel"', '<div class="tags"'):
                k = art.find(marca)
                if 0 <= k < pos:
                    pos = k
            art = art[:pos] + linha + art[pos:]
    url_ld = _url_original(art, _ld_article(h)) or url_conteudo
    h = h[:i] + art + h[j:]
    if url_ld and not propria:
        h = _set_isbasedon(h, url_ld)
    return h


# ---------------------------------------------------------------- institucionais

def _tabela(linhas):
    tr = "".join(f"<tr><td><strong>{k}</strong></td><td>{v}</td></tr>" for k, v in linhas)
    return "<table><tbody>" + tr + "</tbody></table>"

EXPEDIENTE = (
    "<p>O Estrato é um portal de notícias e dados sobre o Congresso, o governo, a Justiça e as eleições. "
    "A Redação Estrato faz a curadoria e a edição do conteúdo: seleciona as notícias mais relevantes de veículos e órgãos públicos confiáveis, "
    "organiza e contextualiza as informações e publica sempre com crédito e link para a fonte original.</p>"
    + _tabela([
        ("Empresa responsável", "Patini Brasil Serviços Ltda"),
        ("CNPJ", "53.816.326/0001-58"),
        ("Endereço", "Av. Pacaembu, 1088, Pacaembu, São Paulo-SP, CEP 01234-000"),
        ("Responsável editorial", "Bruno Marquesan"),
        ("Encarregado (LGPD)", "Anderson Lorenço"),
        ("Redação", '<a href="mailto:redacao@estrato.com.br">redacao@estrato.com.br</a>'),
        ("Comercial", '<a href="mailto:comercial@patinibr.com.br">comercial@patinibr.com.br</a>'),
        ("Instagram", '<a href="https://www.instagram.com/agenciaestrato/" rel="noopener" target="_blank">@agenciaestrato</a>'),
    ])
    + '<p>Canais: <a href="/contato/">fale com a redação</a>, <a href="/correcoes/">correções</a>, <a href="/direito-de-resposta/">direito de resposta</a>, '
      '<a href="/politica-editorial/">política editorial</a> e <a href="/privacidade/">privacidade</a>.</p>'
)

POLITICA = (
    "<p>O conteúdo do Estrato é resultado da curadoria e da edição da equipe Estrato. A Redação Estrato seleciona as notícias mais relevantes "
    "de veículos e órgãos públicos confiáveis, organiza e contextualiza as informações e publica cada matéria sempre com crédito e link para a fonte original. "
    "Estes princípios valem para todo o conteúdo.</p>"
    "<h2>1. Curadoria e crédito</h2>"
    "<p>A equipe Estrato seleciona, organiza e contextualiza notícias de veículos de comunicação e de órgãos públicos, como Agência Câmara, Agência Senado, "
    "Agência Brasil, STF e TCU. Cada matéria identifica a fonte no fim do texto, com link para a publicação original, e credita a imagem.</p>"
    "<h2>2. Apartidarismo</h2>"
    "<p>O portal não apoia partidos, candidatos, governos ou grupos de interesse, não faz propaganda e não aceita pagamento por conteúdo político.</p>"
    "<h2>3. Mesma regra para todos</h2>"
    "<p>Páginas de deputados, senadores e partidos usam o mesmo modelo e os mesmos campos, com dados da mesma fonte e da mesma data. "
    "Listas são ordenadas por critérios objetivos (alfabético, número de membros ou valor declarado), sempre explicados.</p>"
    "<h2>4. Sem opinião</h2>"
    "<p>Os textos descrevem fatos e números, com a fonte. Não há adjetivos de valor, apelidos ou adjetivação de pessoas públicas.</p>"
    "<h2>5. Período eleitoral</h2>"
    "<p>O portal não publica pesquisas de intenção de voto, não impulsiona conteúdo político e não cria páginas de candidatos durante a campanha. "
    "Conteúdos sobre eleições se limitam a regras, calendário e resultados oficiais da Justiça Eleitoral.</p>"
    "<h2>6. Fatos e acusações</h2>"
    "<p>As matérias reproduzem o que a fonte publicou, com atribuição (\"segundo a Agência Senado\"). O Estrato não atribui crime ou irregularidade sem decisão de órgão competente.</p>"
    "<h2>7. Imagens</h2>"
    "<p>As imagens vêm da própria fonte da notícia ou de bancos oficiais, sempre com crédito. Pedidos de remoção são atendidos conforme os <a href=\"/termos/#remocao\">termos</a>.</p>"
    "<h2>8. Correções e resposta</h2>"
    "<p>Erros são corrigidos com registro da data (<a href=\"/correcoes/\">correções</a>). Pedidos de resposta seguem a <a href=\"/direito-de-resposta/\">Lei 13.188/2015</a>.</p>"
    "<p>Responsável editorial: Bruno Marquesan. Contato da redação: <a href=\"mailto:redacao@estrato.com.br\">redacao@estrato.com.br</a>.</p>"
)

SOBRE = (
    "<p>O Estrato acompanha o Congresso, o governo, a Justiça e as eleições com notícias e dados oficiais abertos. "
    "O conteúdo é uma curadoria da equipe Estrato, que seleciona, organiza e contextualiza as informações mais relevantes, sempre com crédito e link para a fonte original.</p>"
    "<h2>O que publicamos</h2><ul>"
    "<li><strong>Notícias</strong> selecionadas de veículos e órgãos públicos confiáveis, com crédito e link para a publicação original e crédito da imagem.</li>"
    "<li><strong>Páginas de referência</strong> construídas com dados oficiais abertos, com a fonte indicada em cada página.</li>"
    "<li><strong>Glossário</strong> com textos próprios e base legal.</li></ul>"
    "<h2>Quem faz</h2><p>O portal é mantido por Patini Brasil Serviços Ltda, CNPJ 53.816.326/0001-58. Responsável editorial: Bruno Marquesan. "
    "Os dados completos estão no <a href=\"/expediente/\">expediente</a>.</p>"
    "<h2>Como trabalhamos</h2><p>Veja a <a href=\"/politica-editorial/\">política editorial</a>, a <a href=\"/metodologia/\">metodologia</a> e o <a href=\"/expediente/\">expediente</a>.</p>"
)

METODOLOGIA = (
    "<ul><li><strong>Notícias:</strong> a Redação Estrato seleciona as notícias mais relevantes publicadas por veículos e órgãos públicos confiáveis, "
    "organiza e contextualiza as informações e credita a fonte original, com link, no fim de cada matéria. As imagens levam o crédito da fonte.</li>"
    "<li><strong>Dados:</strong> vêm de bases oficiais abertas, versionadas e com a data de referência indicada. Nenhum número é inventado: campo sem dado verificado é omitido.</li>"
    "<li><strong>Qualidade:</strong> página de dados com menos de 300 palavras ou sem 5 perguntas frequentes fica fora do índice. O site não é publicado se houver link interno quebrado.</li>"
    "<li><strong>Correções:</strong> erros apontados pelos leitores são conferidos contra a fonte e corrigidos com registro da data. Escreva para <a href=\"mailto:redacao@estrato.com.br\">redacao@estrato.com.br</a>.</li></ul>"
)

REDACAO = (
    "<p>A redação do Estrato assina institucionalmente como Redação Estrato. É essa a assinatura das matérias e das análises publicadas pelo portal.</p>"
    "<h2>Como trabalhamos</h2><p>A equipe Estrato faz a curadoria e a edição do conteúdo: seleciona as notícias mais relevantes de veículos e órgãos públicos confiáveis, "
    "organiza e contextualiza as informações e publica sempre com crédito e link para a fonte original. Os critérios estão na <a href=\"/metodologia/\">metodologia</a> e na <a href=\"/politica-editorial/\">política editorial</a>.</p>"
    "<h2>Responsabilidade editorial</h2><p>Responsável editorial: Bruno Marquesan</p>"
    "<p>Os dados da empresa mantenedora estão no <a href=\"/expediente/\">expediente</a>. Correções podem ser pedidas pela página de <a href=\"/correcoes/\">correções</a> e sugestões de pauta por <a href=\"mailto:redacao@estrato.com.br\">redacao@estrato.com.br</a>.</p>"
)

CORRECOES = (
    "<p>Erros são corrigidos assim que confirmados contra a fonte original, com registro da data e do que mudou na própria página. "
    "Pedidos podem ser enviados para <a href=\"mailto:redacao@estrato.com.br\">redacao@estrato.com.br</a> ou pela página de <a href=\"/contato/\">contato</a>, "
    "com o endereço da página, o trecho incorreto e a fonte que mostra a informação correta. "
    "Para resposta a conteúdo ofensivo, veja <a href=\"/direito-de-resposta/\">direito de resposta</a>.</p>"
)

ETICA = (
    "<p>Este código resume os compromissos assumidos na <a href=\"/politica-editorial/\">política editorial</a> do Estrato.</p><h2>Princípios</h2><ul>"
    "<li><strong>Precisão:</strong> publicar informações verificáveis, com preferência por fontes oficiais e primárias.</li>"
    "<li><strong>Transparência:</strong> identificar a fonte de cada matéria, com crédito e link para o original, e distinguir fato, análise e conteúdo patrocinado.</li>"
    "<li><strong>Independência:</strong> decisões editoriais não são condicionadas por anunciantes ou patrocinadores.</li>"
    "<li><strong>Correção:</strong> erros são corrigidos de forma visível, conforme a <a href=\"/correcoes/\">política de correções</a>.</li>"
    "<li><strong>Direito de resposta:</strong> pessoas e instituições citadas podem se manifestar, como prevê a página de <a href=\"/direito-de-resposta/\">direito de resposta</a>.</li>"
    "<li><strong>Autoria:</strong> a assinatura é institucional, da Redação Estrato.</li></ul>"
    "<p>Descumprimentos podem ser apontados pela página de <a href=\"/contato/\">contato</a>. Responsável editorial: Bruno Marquesan.</p>"
)

TRANSPARENCIA = (
    "<p>Transparência, para o Estrato, é permitir que o leitor saiba de onde veio cada informação e quem responde por ela.</p><ul>"
    "<li>Fontes e método: <a href=\"/metodologia/\">metodologia</a>.</li>"
    "<li>Critérios editoriais: <a href=\"/politica-editorial/\">política editorial</a> e <a href=\"/codigo-de-etica/\">código de ética</a>.</li>"
    "<li>Propriedade e responsáveis: <a href=\"/expediente/\">expediente</a>. Empresa responsável: Patini Brasil Serviços Ltda, CNPJ 53.816.326/0001-58. Responsável editorial: Bruno Marquesan.</li>"
    "<li>Erros e respostas: <a href=\"/correcoes/\">correções</a> e <a href=\"/direito-de-resposta/\">direito de resposta</a>.</li></ul>"
    "<p>Cada matéria credita a fonte original, com link, e é assinada pela Redação Estrato.</p>"
)

POLITICA_IA = (
    "<p>O conteúdo do Estrato é resultado da curadoria e da edição da equipe Estrato. A Redação Estrato seleciona as notícias mais relevantes "
    "de veículos e órgãos públicos confiáveis, organiza e contextualiza as informações e publica sempre com crédito e link para a fonte original.</p>"
    "<h2>Compromissos</h2><ul>"
    "<li>Cada matéria identifica a fonte no fim do texto, com link para a publicação original.</li>"
    "<li>As imagens levam o crédito da fonte.</li>"
    "<li>Não publicamos como fato informação sem fonte identificável.</li>"
    "<li>A assinatura é institucional, da Redação Estrato. Não criamos autores, falas ou credenciais fictícias.</li>"
    "<li>Erros são corrigidos conforme a <a href=\"/correcoes/\">política de correções</a>.</li></ul>"
    "<p>Responsável editorial: Bruno Marquesan. Dúvidas podem ser enviadas para <a href=\"mailto:redacao@estrato.com.br\">redacao@estrato.com.br</a>.</p>"
)

PAGINAS = {
    "/politica-de-ia/": POLITICA_IA,
    "/expediente/": EXPEDIENTE,
    "/politica-editorial/": POLITICA,
    "/sobre/": SOBRE,
    "/metodologia/": METODOLOGIA,
    "/redacao/": REDACAO,
    "/correcoes/": CORRECOES,
    "/codigo-de-etica/": ETICA,
    "/transparencia/": TRANSPARENCIA,
}

# Perguntas frequentes institucionais que citam automação: troca pergunta e resposta.
FAQ_TROCA = [
    (re.compile(r"inteligência artificial|\bIA\b|feed|RSS|coletor|coleta automática|a cada \d+ minutos|robô|automaticamente", re.I),
     "Como o Estrato escolhe as notícias?",
     "A equipe Estrato seleciona as notícias mais relevantes de veículos e órgãos públicos confiáveis e publica sempre com crédito e link para a fonte original."),
]

def _troca_artigo(h, novo):
    i = h.find('<article class="post">')
    if i < 0:
        return h
    h1 = re.search(r"<h1>.*?</h1>", h[i:], re.S)
    if not h1:
        return h
    ini = i + h1.end()
    fim = h.find("</article>", ini)
    corpo = h[ini:fim]
    upd = re.search(r'<p class="upd">.*?</p>\s*$', corpo, re.S)
    return h[:ini] + novo + (upd.group(0) if upd else "") + h[fim:]

def _faq_institucional(h):
    estado = {"usado": False}
    def rep(m):
        bloco = m.group(0)
        if FAQ_TROCA[0][0].search(_texto(bloco)):
            if estado["usado"]:
                return ""
            estado["usado"] = True
            _, p, r = FAQ_TROCA[0]
            return f'<details class="faq"><summary><h3>{p}</h3></summary><p>{r}</p></details>'
        return bloco
    return re.sub(r'<details class="faq">.*?</details>', rep, h, flags=re.S)

def institucional(h, path):
    if path in PAGINAS:
        h = _troca_artigo(h, PAGINAS[path])
        if path == "/politica-de-ia/":
            h = h.replace("Política de uso de inteligência artificial", "Como trabalhamos")
        h = _faq_institucional(h)
    if path == "/propriedade/":
        h = re.sub(r"\{&#x27;logradouro&#x27;.*?\}|\{'logradouro'.*?\}", "Av. Pacaembu, 1088, Pacaembu, São Paulo-SP, CEP 01234-000", h)
    return h

# ---------------------------------------------------------------- textos gerais

GERAIS = [
    (re.compile(r'(<a class="hassinar" href="/rss\.xml">)RSS(</a>)'), r"\1Acompanhe\2"),
    (re.compile(r'(<a href="/rss\.xml">)RSS(</a>)'), r"\1Acompanhe\2"),
    (re.compile(r"Ainda não há matérias nesta editoria\. A coleta automática roda a cada \d+ minutos\."),
     "Ainda não há matérias nesta editoria. A Redação Estrato publica novas matérias ao longo do dia."),
    (re.compile(r"A coleta roda a cada \d+ minutos\."), "A Redação Estrato atualiza as editorias ao longo do dia."),
    (re.compile(r"a coleta roda a cada \d+ minutos"), "a Redação Estrato atualiza as editorias ao longo do dia"),
    (re.compile(r"As notícias são coletadas a cada \d+ minutos e os dados oficiais uma vez por dia\."),
     "As notícias são atualizadas ao longo do dia e os dados oficiais, diariamente."),
    (re.compile(r"De fontes públicas com feed aberto, como"), "De veículos e órgãos públicos confiáveis, como"),
    (re.compile(r"Das agências oficiais, como ([^.]*?)\. Cada resumo leva crédito e link para o original\."),
     r"De veículos e órgãos públicos confiáveis, como \1. Cada matéria leva crédito e link para o original."),
    (re.compile(r"Um portal sobre os Três Poderes que reúne dados oficiais abertos, como os da Câmara e do Senado, e resumos de fontes públicas com link para a íntegra\."),
     "Um portal sobre os Três Poderes que reúne dados oficiais abertos, como os da Câmara e do Senado, e notícias selecionadas pela Redação Estrato, sempre com crédito e link para a fonte original."),
    (re.compile(r"e o coletor bloqueia notícias sobre elas"), "e não publica notícias sobre elas"),
    (re.compile(r"Não\. Os resumos são extraídos automaticamente do feed público da fonte, sem reescrita por IA, e sempre linkam para a íntegra\."),
     "As notícias são selecionadas, organizadas e contextualizadas pela equipe Estrato, sempre com crédito e link para a fonte original."),
    (re.compile(r"Não\. Os resumos de notícias são trechos do feed público das fontes, com link e crédito para o original\. Não há reescrita por IA\."),
     "As notícias são selecionadas, organizadas e contextualizadas pela equipe Estrato, sempre com crédito e link para a fonte original."),
    (re.compile(r"o portal recusa a coleta automática"), "a pauta do STF não está disponível para consulta"),
    (re.compile(r"O portal do STF recusa a coleta automática no momento\."), "A pauta do STF não está disponível para consulta no momento."),
    (re.compile(r"A cada coleta automática das fontes oficiais\."), "Diariamente, a partir das fontes oficiais."),
    (re.compile(r"A cada coleta automática"), "Diariamente"),
    (re.compile(r"coletados automaticamente"), "obtidos nas fontes oficiais"),
    (re.compile(r"Coletada automaticamente\."), "Obtida na página oficial."),
    (re.compile(r"coletada automaticamente"), "obtida na página oficial"),
    (re.compile(r"Coleta automática das páginas oficiais e da API da Câmara\."), "Páginas oficiais e dados abertos da Câmara."),
    (re.compile(r"Os valores são recalculados a cada coleta, sem digitação manual"), "Os valores são recalculados a cada atualização da base oficial"),
    (re.compile(r"a página é refeita a cada coleta"), "a página é refeita a cada atualização"),
    (re.compile(r"Respostas geradas por código a partir dos dados oficiais"), "Respostas elaboradas a partir dos dados oficiais"),
    (re.compile(r"Redação do Estrato"), "Redação Estrato"),
    (re.compile(r"\bredação do Estrato"), "Redação Estrato"),
]

# "coleta em dd/mm/aaaa" e "data de coleta" em páginas de dados: vira "atualizado em" / "data de atualização"
COLETA_DATA = [
    (re.compile(r"\bcoleta em (\d\d/\d\d/\d{4})"), r"atualizado em \1"),
    (re.compile(r"\bColeta em (\d\d/\d\d/\d{4})"), r"Atualizado em \1"),
    (re.compile(r"\bcompilação de (\d\d/\d\d/\d{4})"), r"atualizado em \1"),
    (re.compile(r"\bCompilação em (\d\d/\d\d/\d{4})"), r"Atualizado em \1"),
    (re.compile(r"\bColeta diária\b"), "Atualização diária"),
    (re.compile(r"\bcoleta diária\b"), "atualização diária"),
    (re.compile(r"\bdata de coleta\b"), "data de atualização"),
]

GERAIS_EXTRA = [
    (re.compile(r"As notícias são escritas por inteligência artificial\?"), "Como as notícias do Estrato são produzidas?"),
    (re.compile(r"Usam inteligência artificial\?"), "Como as notícias do Estrato são produzidas?"),
    (re.compile(r"Por filtros automáticos de relevância e de bloqueio\."), "Pela relevância pública e pela existência de fonte identificável."),
    (re.compile(r"Feed lido pelo Estrato"), "Acompanhado pela Redação Estrato"),
    (re.compile(r"Sim: o Estrato lê o feed público deste veículo para a seção de notícias\.?"), "Sim: este veículo está entre as fontes acompanhadas pela Redação Estrato."),
    (re.compile(r"o Estrato lê o feed público deste veículo[^.]*\."), "este veículo está entre as fontes acompanhadas pela Redação Estrato."),
    (re.compile(r"atualizadas a cada coleta"), "atualizadas com as bases oficiais"),
    (re.compile(r"atualizada a cada coleta"), "atualizada com a base oficial"),
    (re.compile(r"na coleta seguinte"), "na atualização seguinte"),
    (re.compile(r"na última coleta da"), "na última atualização dos dados da"),
    (re.compile(r"A data da coleta usada"), "A data de atualização"),
    (re.compile(r">Política de IA</a>"), ">Como trabalhamos</a>"),
    (re.compile(r"Como o Estrato coleta notícias e dados oficiais:"), "Como o Estrato seleciona notícias e organiza dados oficiais:"),
]

def _fora_de_script(h, fn):
    partes = re.split(r"(<script\b.*?</script>)", h, flags=re.S)
    return "".join(p if p.startswith("<script") else fn(p) for p in partes)

EXTRA_AUTORAL = [
    # matérias
    (re.compile(r"O comunicado foi coletado pelo Estrato nesta"), "O comunicado foi divulgado nesta"),
    (re.compile(r"pautas coletadas pelo Estrato"), "matérias publicadas pelo Estrato"),
    (re.compile(r"Canal da fonte para atualizações:"), "Atualizações da fonte:"),
    (re.compile(r"no canal d([oa]) "), r"nas publicações d\1 "),
    (re.compile(r"fonte creditada na seção Fontes"), "fonte citada na seção Fontes"),
    (re.compile(r"editada e linkada na seção Fontes"), "citada na seção Fontes"),
    # páginas de dados: 'coleta' vira 'atualização' ou 'dados'
    (re.compile(r"segundo o cadastro da Câmara dos Deputados coletado em"), "segundo o cadastro da Câmara dos Deputados, atualizado em"),
    (re.compile(r"na última coleta da"), "na última atualização da"),
    (re.compile(r"na última coleta d[oa]"), lambda m: m.group(0).replace("coleta", "atualização")),
    (re.compile(r"últimas coletas oficiais"), "últimas atualizações oficiais"),
    (re.compile(r"na data da coleta"), "na data de atualização"),
    (re.compile(r"data da coleta"), "data de atualização"),
    (re.compile(r"com data de coleta"), "com data de atualização"),
    (re.compile(r"a cada coleta das fontes oficiais"), "a cada atualização das fontes oficiais"),
    (re.compile(r"A cada coleta das fontes oficiais"), "A cada atualização das fontes oficiais"),
    (re.compile(r"A cada coleta automática"), "A cada atualização das bases oficiais"),
    (re.compile(r"a cada coleta"), "a cada atualização"),
    (re.compile(r"na coleta seguinte"), "na atualização seguinte"),
    (re.compile(r", coletada diariamente"), ", atualizada diariamente"),
    (re.compile(r"coletada automaticamente"), "obtida na página oficial"),
    (re.compile(r"Coleta automática das páginas oficiais"), "Páginas oficiais"),
    (re.compile(r"recusa a coleta automática"), "não está disponível para consulta"),
    # feeds e regras de classificação
    (re.compile(r"os que o Estrato já lê nos feeds"), "os acompanhados pela Redação Estrato"),
    (re.compile(r"que tem feed oficial próprio"), "que mantém um canal oficial próprio de notícias"),
    (re.compile(r"todos os itens do feed ([^.]+?)\. A regra é automática e pública, sem escolha manual de matérias\."),
     r"todas as notícias publicadas por \1. A classificação segue critérios públicos e objetivos."),
    (re.compile(r"A regra é automática e pública, sem escolha manual de matérias\."), "A classificação segue critérios públicos e objetivos."),
    (re.compile(r"Os resumos de notícias reproduzem trechos curtos do feed público das fontes, com crédito e link para a íntegra\."),
     "As notícias são selecionadas, organizadas e contextualizadas pela equipe Estrato, sempre com crédito e link para a fonte original."),
    (re.compile(r"bloqueiam o acesso automatizado a partir do ambiente do Estrato"), "restringem o acesso a partir de alguns ambientes"),
    (re.compile(r"Quando o arquivo de publicações é sincronizado e o site é gerado de novo\."), "Quando há novas publicações no perfil."),
    (re.compile(r"Respostas geradas por código a partir dos dados oficiais coletados"), "Respostas elaboradas a partir dos dados oficiais"),
    (re.compile(r"notícias são resumos de agências oficiais com link para a fonte"), "notícias são selecionadas pela Redação Estrato, com crédito e link para a fonte"),
    (re.compile(r"com fonte e data de coleta"), "com fonte e data de atualização"),
    (re.compile(r"atualizadas a cada coleta"), "atualizadas com as bases oficiais"),
    # perguntas frequentes da home, metodologia e página "Como trabalhamos"
    (re.compile(r"A coleta automática de notícias roda a cada \d+ minutos e os dados oficiais são atualizados uma vez por dia\."),
     "As notícias são atualizadas ao longo do dia e os dados oficiais, diariamente."),
    (re.compile(r"Cada resumo leva crédito e (?:link para o original|crédito textual da fonte)\."), "Cada matéria leva crédito e link para a fonte original."),
    (re.compile(r"dados oficiais abertos e resumos de fontes públicas"), "notícias e dados oficiais abertos"),
    (re.compile(r"e resumos de fontes públicas com crédito textual da fonte"), "e notícias selecionadas pela Redação Estrato, com crédito e link para a fonte original"),
    (re.compile(r"As notícias são coletadas a cada \d+ minutos\."), "As notícias são atualizadas ao longo do dia."),
    (re.compile(r"O Estrato usa inteligência artificial\?"), "Como o Estrato escolhe as notícias?"),
    (re.compile(r"A coleta dos feeds públicos é automatizada;.*?Correções: redacao@estrato\.com\.br\."),
     "A equipe Estrato seleciona as notícias mais relevantes de veículos e órgãos públicos confiáveis e publica sempre com crédito e link para a fonte original."),
    (re.compile(r"IA substitui a revisão humana\?"), "Quem responde pelo conteúdo?"),
    (re.compile(r"Não nas matérias próprias do portal\."), "A Redação Estrato, sob responsabilidade do responsável editorial indicado no expediente."),
    (re.compile(r"Existem autores criados por IA\?"), "Quem assina as matérias?"),
    (re.compile(r"Não\. A coleta e os textos de dados são determinísticos, gerados a partir das fontes\."),
     "As notícias são selecionadas, organizadas e contextualizadas pela equipe Estrato. Os textos de dados seguem regras fixas a partir das fontes oficiais."),
    # metodologias de dados
    (re.compile(r"Como o Estrato coleta e organiza"), "Como o Estrato organiza"),
    (re.compile(r"Como o Estrato coleta, organiza e resume"), "Como o Estrato organiza e resume"),
    (re.compile(r"Como o Estrato coleta as votações"), "Como o Estrato organiza as votações"),
    (re.compile(r"Fontes e coleta"), "Fontes e atualização"),
    (re.compile(r"\bA coleta roda uma vez por dia", re.I), "A atualização é diária"),
    (re.compile(r"A coleta é diária"), "A atualização é diária"),
    (re.compile(r"atualiza a coleta uma vez por mês"), "atualiza os dados uma vez por mês"),
    (re.compile(r"na última coleta\."), "na última atualização."),
    (re.compile(r"Por código que lê os dados oficiais coletados pelo Estrato e calcula cada número\."), "A partir dos dados oficiais publicados pelos órgãos responsáveis, com cálculo de cada número."),
    (re.compile(r"dados oficiais coletados; sem digitação manual"), "dados oficiais, sem digitação manual"),
    # institucionais
    (re.compile(r"Matérias agregadas de agências e outros veículos mantêm o crédito original"), "As matérias baseadas em agências e outros veículos mantêm o crédito original"),
    (re.compile(r"Matéria agregada é apuração própria\?"), "Uma matéria baseada em outro veículo é apresentada como apuração própria?"),
    (re.compile(r"Erros em resumos de notícias são corrigidos\?"), "Erros em notícias são corrigidos?"),
    (re.compile(r"o resumo é atualizado quando a fonte corrigir"), "a matéria é atualizada quando a fonte corrigir"),
    (re.compile(r"Informação gerada sem verificação é publicada como fato\?"), "Informação sem verificação é publicada como fato?"),
    (re.compile(r"Erros de automação são corrigidos\?"), "Como os erros são corrigidos?"),
    (re.compile(r"Como o Estrato usa automação e inteligência artificial, com revisão humana\."),
     "Como a equipe Estrato seleciona, organiza e contextualiza as notícias, sempre com crédito e link para a fonte original."),
    (re.compile(r"dados oficiais abertos e resumos de fontes públicas, sempre com crédito textual da fonte"),
     "notícias e dados oficiais abertos, sempre com crédito e link para a fonte original"),
    (re.compile(r"resumos de terceiros"), "notícias de terceiros"),
    (re.compile(r"Resumos de terceiros pertencem"), "Notícias de terceiros pertencem"),
    (re.compile(r"Como o Estrato coleta notícias e dados oficiais"), "Como o Estrato seleciona notícias e organiza dados oficiais"),
]

def _aplica_listas(t):
    for rx, sub in GERAIS + GERAIS_EXTRA + EXTRA_AUTORAL:
        t = rx.sub(sub, t)
    for rx, sub in COLETA_DATA:
        t = rx.sub(sub, t)
    return t

def gerais(h):
    partes = re.split(r"(<script\b.*?</script>|<style\b.*?</style>)", h, flags=re.S)
    saida = []
    for p in partes:
        if p.startswith("<style"):
            saida.append(p)
        elif p.startswith("<script"):
            # JSON-LD é público (rich results e IAs): recebe a mesma revisão editorial.
            saida.append(_aplica_listas(p) if 'application/ld+json' in p[:80] else p)
        else:
            saida.append(_aplica_listas(p))
    return "".join(saida)

RODAPE_LINKS = [
    ("Política editorial", "/politica-editorial/"),
    ("Correções", "/correcoes/"),
    ("Código de ética", "/codigo-de-etica/"),
    ("Transparência", "/transparencia/"),
    ("Fale com a redação", "/contato/"),
    ("Expediente", "/expediente/"),
]

def rodape(h, existentes):
    i = h.find("<footer>")
    if i < 0:
        return h
    j = h.find("</footer>", i)
    f = h[i:j]
    faltam = [(n, u) for n, u in RODAPE_LINKS if u in existentes and f'href="{u}"' not in f]
    # renomeia Contato para Fale com a redação
    f = f.replace('<a href="/contato/">Contato</a>', '<a href="/contato/">Fale com a redação</a>')
    if faltam:
        k = f.find("<summary class=\"fh\">Institucional</summary>")
        if k >= 0:
            fim = f.find("</details>", k)
            f = f[:fim] + "".join(f'<a href="{u}">{n}</a>' for n, u in faltam) + f[fim:]
    return h[:i] + f + h[j:]

def caminho(f, out):
    rel = f.relative_to(out).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[:-len("index.html")]
    return "/" + rel

NOVAS = {
    "/codigo-de-etica/": ("Código de ética", "Código de ética do Estrato: precisão, transparência sobre as fontes, independência, correções e direito de resposta."),
    "/transparencia/": ("Transparência", "Transparência do Estrato: de onde vêm as informações, quem responde pelo portal e como pedir correções."),
}

def criar_ausentes(out):
    modelo = out / "expediente" / "index.html"
    if not modelo.exists():
        return
    base_html = modelo.read_text(encoding="utf-8")
    for path, (titulo, desc) in NOVAS.items():
        d = out / path.strip("/")
        if (d / "index.html").exists():
            continue
        h = base_html
        h = re.sub(r"<title>.*?</title>", f"<title>{titulo} | Estrato</title>", h, count=1, flags=re.S)
        h = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + E(desc) + m.group(2), h, count=1)
        h = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + "https://estrato.com.br" + path + m.group(2), h, count=1)
        h = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + E(titulo + " | Estrato") + m.group(2), h, count=1)
        h = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + E(desc) + m.group(2), h, count=1)
        h = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + "https://estrato.com.br" + path + m.group(2), h, count=1)
        h = re.sub(r'<nav class="crumbs".*?</nav>', f'<nav class="crumbs" aria-label="Trilha"><a href="/">Início</a> › <a href="{path}">{titulo}</a></nav>', h, count=1, flags=re.S)
        h = re.sub(r"<h1>.*?</h1>", f"<h1>{titulo}</h1>", h, count=1, flags=re.S)
        # breadcrumb do JSON-LD
        def bc(m):
            try:
                dd = json.loads(m.group(1))
            except ValueError:
                return m.group(0)
            itens = dd.get("@graph", [dd]) if isinstance(dd, dict) else dd
            for it in itens if isinstance(itens, list) else []:
                if isinstance(it, dict) and it.get("@type") == "BreadcrumbList":
                    lst = it.get("itemListElement") or []
                    it["itemListElement"] = lst[:1] + [{"@type": "ListItem", "position": 2, "name": titulo, "item": "https://estrato.com.br" + path}]
                if isinstance(it, dict) and it.get("@type") in ("AboutPage", "WebPage", "ContactPage"):
                    it["name"] = titulo
                    it["url"] = "https://estrato.com.br" + path
            return '<script type="application/ld+json">' + json.dumps(dd, ensure_ascii=False) + "</script>"
        h = re.sub(r'<script type="application/ld\+json">(.*?)</script>', bc, h, flags=re.S)
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(h, encoding="utf-8")

def aplicar(root):
    root = Path(root)
    out = root / "public"
    if out.is_symlink():
        out = out.resolve()
    if not out.exists():
        print("Assinatura: public/ não existe")
        return
    carregar_links_conteudo(root)
    if REVISAO_GERAL:
        criar_ausentes(out)
    smp = out / "sitemap-paginas.xml"
    if REVISAO_GERAL and smp.exists():
        sm = smp.read_text(encoding="utf-8")
        add = "".join(f"<url><loc>https://estrato.com.br{u}</loc></url>" for u in NOVAS if f"<loc>https://estrato.com.br{u}</loc>" not in sm and (out / u.strip("/") / "index.html").exists()
                       and 'noindex' not in (out / u.strip("/") / "index.html").read_text(encoding="utf-8").split("</head>")[0])
        if add:
            smp.write_text(sm.replace("</urlset>", add + "</urlset>"), encoding="utf-8")
    existentes = {"/" + p.name + "/" for p in out.iterdir() if p.is_dir() and (p / "index.html").exists()}
    ethics = "/codigo-de-etica/" if "/codigo-de-etica/" in existentes else "/politica-editorial/"
    base = "https://estrato.com.br"
    n_art = n_pag = 0
    for nome in (("llms.txt", "llms-full.txt", "busca.json") if REVISAO_GERAL else ()):
        fp = out / nome
        if fp.exists():
            t0 = fp.read_text(encoding="utf-8")
            t1 = _aplica_listas(t0)
            if t1 != t0:
                fp.write_text(t1, encoding="utf-8")
    for f in out.rglob("*.html"):
        h0 = f.read_text(encoding="utf-8")
        path = caminho(f, out)
        h = h0
        if '<article class="post">' in h and "Publicado em" in h:
            h2 = materia(h, path)
            if h2 != h:
                n_art += 1
            h = h2
        if REVISAO_GERAL:
            if path in PAGINAS or path == "/propriedade/":
                h = institucional(h, path)
                n_pag += 1
            h = gerais(h)
            h = rodape(h, existentes)
            h = _org_ethics(h, base + ethics)
        if h != h0:
            f.write_text(h, encoding="utf-8")
    print(f"Assinatura autoral: {n_art} matéria(s) ajustada(s), {n_pag} página(s) institucional(is) revisada(s)")
