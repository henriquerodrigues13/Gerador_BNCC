"""Gera a amostra: 10 questões por unidade temática em cada ano (150 itens).

Uso:
  python gerar_amostra.py --teste-rapido  # 3 itens do 5º ano (fácil, moderado, difícil)
  python gerar_amostra.py --teste      # 9 itens (3 anos x 3 dificuldades)
  python gerar_amostra.py              # amostra completa (retoma se interromper)
"""
import argparse, hashlib, json, random, re, threading, time, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal

import psutil
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

BASE = Path(__file__).resolve().parent
MODELO = BASE / "modelos" / "Qwen3.5-4B-Q4_K_M.gguf"
LETRAS = "ABCDE"
DIFICULDADES = ["Fácil", "Moderado", "Difícil"]
CODIGO_DIF = {"Fácil": "EASY", "Moderado": "MEDIUM", "Difícil": "HARD"}
VERSAO_PROMPT = "system_v1"
SYSTEM = (
    "Você é um gerador de questões de matemática no padrão SAEB para a educação básica brasileira. "
    "Gere EXATAMENTE a quantidade de questões de múltipla escolha pedida, cada uma com 5 alternativas "
    "(A a E), conforme o ano escolar, a habilidade e a dificuldade pedidos. Responda APENAS com JSON "
    'válido, sem texto extra, no schema: {"questoes": [{"enunciado": str, "alternativas": {"A": str, '
    '"B": str, "C": str, "D": str, "E": str}, "resolucao_passo_a_passo": str, "resposta_correta": '
    '"A|B|C|D|E", "difficulty": "EASY|MEDIUM|HARD"}, ...]}. Resolva passo a passo antes de decidir a '
    'resposta. O campo "resposta_correta" deve ser a LETRA da alternativa correta. O campo "difficulty" '
    "reflete a dificuldade pedida (Fácil=EASY, Moderado=MEDIUM, Difícil=HARD). Use os sinais - + x ÷ "
    "nas contas. A questão deve ser autocontida, sem depender de figuras, imagens ou gráficos."
)


class Alternativas(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    A: str = Field(min_length=1)
    B: str = Field(min_length=1)
    C: str = Field(min_length=1)
    D: str = Field(min_length=1)
    E: str = Field(min_length=1)


class Questao(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enunciado: str = Field(min_length=10)
    alternativas: Alternativas
    resolucao_passo_a_passo: str = Field(min_length=10)
    resposta_correta: Literal["A", "B", "C", "D", "E"]
    difficulty: Literal["EASY", "MEDIUM", "HARD"]

    @field_validator("alternativas")
    @classmethod
    def alternativas_distintas(cls, v):
        if len(set(v.model_dump().values())) != 5:
            raise ValueError("alternativas repetidas")
        return v


class Resposta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questoes: list[Questao] = Field(min_length=1, max_length=1)


def montar_plano(habilidades, semente, por_grupo):
    rng = random.Random(semente)
    grupos = defaultdict(list)
    for h in habilidades:
        if h["geracao_texto"] == "direta":
            grupos[(h["ano"], h["unidade_tematica"])].append(h)
    plano = []
    for g, chave in enumerate(sorted(grupos)):
        fila = []
        for i in range(por_grupo):
            if not fila:  # usa todas as habilidades antes de repetir
                fila = rng.sample(grupos[chave], len(grupos[chave]))
            hab = fila.pop()
            dif = DIFICULDADES[(i + g) % 3]
            plano.append({"item_id": f"{hab['codigo']}-{CODIGO_DIF[dif]}-g{g:02d}-{i:02d}",
                          "habilidade": hab, "dificuldade": dif})
    rng.shuffle(plano)
    return plano


def montar_teste_rapido(habilidades, semente):
    """Três itens do 5º ano, um por dificuldade, em habilidades diferentes."""
    candidatas = [h for h in habilidades if h["ano"] == 5 and h["geracao_texto"] == "direta"]
    sorteadas = random.Random(semente).sample(candidatas, len(DIFICULDADES))
    return [{"item_id": f"{h['codigo']}-{CODIGO_DIF[d]}-teste", "habilidade": h, "dificuldade": d}
            for h, d in zip(sorteadas, DIFICULDADES)]


def extrair_json(texto):
    """Devolve (dados, json_puro, json_extraido)."""
    try:
        return json.loads(texto.strip()), True, False
    except json.JSONDecodeError:
        pass
    leitor = json.JSONDecoder()
    for m in re.finditer(r"\{", texto):
        try:
            dados, _ = leitor.raw_decode(texto[m.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(dados, dict) and "questoes" in dados:
            return dados, False, True
    return None, False, False


NUM = r"\d+(?:\.\d{3})*(?:,\d+)?"


def numero(s):
    return float(s.replace(".", "").replace(",", "."))


def conferir_gabarito(q):
    texto = q.resolucao_passo_a_passo
    certas = []
    # confere apenas contas simples (a op b = c); expressões maiores ficam para a revisão
    padrao = rf"(?<![\d.,])(?<![-+x÷] )({NUM}) ([-+x÷]) ({NUM}) = ({NUM})"
    for a, op, b, c in re.findall(padrao, texto):
        a, b, c = numero(a), numero(b), numero(c)
        if op == "÷" and b == 0:
            certas.append(False)
            continue
        r = a + b if op == "+" else a - b if op == "-" else a * b if op == "x" else a / b
        certas.append(abs(r - c) < 0.01)
    finais = re.findall(rf"= (?:R\$ ?)?({NUM})", texto)
    alternativa = re.findall(NUM, getattr(q.alternativas, q.resposta_correta))
    if not finais or len(alternativa) != 1:
        return False if False in certas else None
    return all(certas) and abs(numero(finais[-1]) - numero(alternativa[0])) < 0.01


def conferir_dificuldade(q, pedida):
    total = len(re.findall(r"(?<=\d)\s*[-+x÷]\s*(?=\d)", q.resolucao_passo_a_passo))
    if total == 0:
        return None
    return {1: "Fácil", 2: "Moderado"}.get(total, "Difícil") == pedida


def assinatura(enunciado):
    s = unicodedata.normalize("NFKD", enunciado.lower()).encode("ascii", "ignore").decode()
    return hashlib.sha256(" ".join(s.split()).encode()).hexdigest()


def embaralhar(q, semente):
    textos = q.alternativas.model_dump()
    ordem = random.Random(semente).sample(LETRAS, 5)
    dados = q.model_dump()
    dados["alternativas"] = {nova: textos[antiga] for nova, antiga in zip(LETRAS, ordem)}
    dados["resposta_correta"] = LETRAS[ordem.index(q.resposta_correta)]
    return dados


class PicoRAM:
    def __enter__(self):
        self.proc, self.pico, self.fim = psutil.Process(), 0, threading.Event()
        self.t = threading.Thread(target=self._medir, daemon=True)
        self.t.start()
        return self

    def _medir(self):
        while True:
            self.pico = max(self.pico, self.proc.memory_info().rss)
            if self.fim.wait(0.1):
                return

    def __exit__(self, *_):
        self.fim.set()
        self.t.join()
        self.mb = round(self.pico / 1024**2, 1)


def gerar(llm, mensagens, semente, a):
    partes, tokens, inicio = [], 0, time.perf_counter()
    for bloco in llm.create_chat_completion(messages=mensagens, temperature=0.7, top_p=0.9,
                                            repeat_penalty=a.repeat_penalty,
                                            max_tokens=a.max_tokens, seed=semente, stream=True):
        trecho = bloco["choices"][0]["delta"].get("content")
        if trecho:
            partes.append(trecho)
            tokens += 1
        if time.perf_counter() - inicio > a.tempo_limite:
            return "".join(partes), tokens, "tempo limite excedido"
    return "".join(partes), tokens, None


def ler_jsonl(caminho):
    linhas = []
    if caminho.exists():
        for linha in caminho.read_text(encoding="utf-8").split("\n"):
            try:
                linhas.append(json.loads(linha))
            except json.JSONDecodeError:
                pass
    return linhas


def anexar(caminho, registro):
    with caminho.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def exportar(pasta, planejados):
    aceitas = ler_jsonl(pasta / "aceitas.jsonl")
    tentativas = ler_jsonl(pasta / "tentativas.jsonl")
    for antigo in pasta.glob("revisao_*.txt"):
        antigo.unlink()
    for n in range(0, len(aceitas), 25):
        blocos = []
        for i, r in enumerate(aceitas[n:n + 25], n + 1):
            q = r["questao"]
            alts = "\n".join(f"{k}) {v}" for k, v in q["alternativas"].items())
            blocos.append(f"### {i}. {r['item_id']} | {r['ano']}º ano | {r['unidade_tematica']} | "
                          f"{r['dificuldade']}\nHabilidade: {r['habilidade_texto']}\n\n{q['enunciado']}\n"
                          f"{alts}\nGabarito: {q['resposta_correta']}\n"
                          f"Resolução: {q['resolucao_passo_a_passo']}\n")
        (pasta / f"revisao_{n // 25 + 1:02d}.txt").write_text("\n".join(blocos), encoding="utf-8")
    tempos = sorted(t["tempo_resposta_s"] for t in tentativas)
    resumo = {
        "itens_planejados": planejados,
        "aceitas": len(aceitas),
        "aceitas_na_1a": sum(r["tentativas"] == 1 for r in aceitas),
        "tentativas": len(tentativas),
        "json_puro": sum(t["json_puro"] for t in tentativas),
        "json_extraido": sum(t["json_extraido"] for t in tentativas),
        "tempo_medio_s": round(sum(tempos) / len(tempos), 1) if tempos else None,
        "tempo_maximo_s": tempos[-1] if tempos else None,
        "ram_pico_mb": max((t["ram_pico_mb"] for t in tentativas), default=None),
        "dificuldade_conferida": dict(Counter(str(r["dificuldade_conferida"]) for r in aceitas)),
        "gabarito_conferido": dict(Counter(str(r["gabarito_conferido"]) for r in aceitas)),
        "repetidas": sum(r["repetida"] for r in aceitas),
        "letras_originais": dict(sorted(Counter(r["letra_original"] for r in aceitas).items())),
    }
    texto = json.dumps(resumo, ensure_ascii=False, indent=2)
    (pasta / "resumo.json").write_text(texto, encoding="utf-8")
    print(texto)
    return resumo


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modelo", type=Path, default=MODELO)
    p.add_argument("--habilidades", type=Path, default=BASE / "dados" / "habilidades.json")
    p.add_argument("--saida", type=Path, default=BASE / "saidas")
    modos = p.add_mutually_exclusive_group()
    modos.add_argument("--teste", action="store_true")
    modos.add_argument("--teste-rapido", action="store_true")
    p.add_argument("--por-grupo", type=int, default=10)
    p.add_argument("--semente", type=int, default=42)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument("--tempo-limite", type=int, default=600)
    p.add_argument("--repeat-penalty", type=float, default=1.1)
    a = p.parse_args()

    habilidades = json.loads(a.habilidades.read_text(encoding="utf-8"))
    plano = montar_plano(habilidades, a.semente, a.por_grupo)
    if a.teste:
        escolhidos = {}
        for item in plano:
            escolhidos.setdefault((item["habilidade"]["ano"], item["dificuldade"]), item)
        plano = list(escolhidos.values())
    pasta = a.saida / (f"{'teste' if a.teste else 'amostra'}-s{a.semente}-g{a.por_grupo}")
    if a.teste_rapido:  # pasta nova a cada execução, para sempre gerar de novo
        plano = montar_teste_rapido(habilidades, a.semente)
        pasta = a.saida / f"teste-rapido-{time.strftime('%Y%m%d-%H%M%S')}"
    if not a.modelo.is_file():
        raise SystemExit(f"Modelo não encontrado: {a.modelo}")
    pasta.mkdir(parents=True, exist_ok=True)

    from llama_cpp import Llama
    ram_base = round(psutil.Process().memory_info().rss / 1024**2, 1)
    inicio = time.perf_counter()
    llm = Llama(model_path=str(a.modelo), n_ctx=4096, n_threads=a.threads, n_gpu_layers=0,
                seed=a.semente, verbose=False)
    carga = round(time.perf_counter() - inicio, 2)

    aceitas = ler_jsonl(pasta / "aceitas.jsonl")
    prontos = {r["item_id"] for r in aceitas}
    vistas = {assinatura(r["questao"]["enunciado"]) for r in aceitas}
    feitas = Counter(t["item_id"] for t in ler_jsonl(pasta / "tentativas.jsonl"))

    for n, item in enumerate(plano, 1):
        iid, h, dif = item["item_id"], item["habilidade"], item["dificuldade"]
        if iid in prontos or feitas[iid] >= 2:
            continue
        mensagens = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Gere 1 questão(ões) de matemática. Ano: {h['ano']}º ano. "
                                        f"Habilidade: {h['codigo']} — {h['texto']}. Dificuldade: {dif}."},
        ]
        for tentativa in range(feitas[iid] + 1, 3):
            semente = a.semente + n * 10 + tentativa
            t0 = time.perf_counter()
            with PicoRAM() as ram:
                try:
                    bruto, tokens, erro = gerar(llm, mensagens, semente, a)
                except Exception as e:
                    bruto, tokens, erro = "", 0, f"erro na geração: {e}"
            tempo = round(time.perf_counter() - t0, 2)
            dados, puro, extraido = extrair_json(bruto)
            questao = None
            if erro is None:
                if dados is None:
                    erro = "JSON inválido"
                else:
                    try:
                        questao = Resposta.model_validate(dados).questoes[0]
                    except ValidationError as e:
                        erro = f"schema: {e.errors()[0]['loc']} {e.errors()[0]['msg']}"
            anexar(pasta / "tentativas.jsonl", {
                "item_id": iid, "tentativa": tentativa, "semente": semente,
                "versao_prompt": VERSAO_PROMPT, "modelo": a.modelo.name, "threads": a.threads, "repeat_penalty": a.repeat_penalty, "max_tokens": a.max_tokens,
                "tempo_carga_s": carga, "ram_base_mb": ram_base, "tempo_resposta_s": tempo,
                "ram_pico_mb": ram.mb, "tokens_saida": tokens,
                "tokens_por_s": round(tokens / tempo, 2) if tempo else None,
                "json_puro": puro, "json_extraido": extraido, "aceita": questao is not None,
                "erro": erro, "resposta_bruta": bruto})
            print(f"[{n}/{len(plano)}] {iid} tentativa {tentativa}: "
                  f"{'aceita' if questao else erro} ({tempo}s)", flush=True)
            if questao:
                marca = assinatura(questao.enunciado)
                anexar(pasta / "aceitas.jsonl", {
                    "item_id": iid, "ano": h["ano"], "unidade_tematica": h["unidade_tematica"],
                    "habilidade": h["codigo"], "habilidade_texto": h["texto"], "dificuldade": dif,
                    "questao": embaralhar(questao, semente), "letra_original": questao.resposta_correta,
                    "tentativas": tentativa,
                    "dificuldade_pedida_no_json": questao.difficulty == CODIGO_DIF[dif],
                    "dificuldade_conferida": conferir_dificuldade(questao, dif),
                    "gabarito_conferido": conferir_gabarito(questao),
                    "repetida": marca in vistas, "revisao_humana": None})
                vistas.add(marca)
                break
    resumo = exportar(pasta, len(plano))
    if a.teste_rapido:
        ok = resumo["aceitas"] == len(plano)
        print(f"\nTESTE RÁPIDO {'APROVADO' if ok else 'REPROVADO'}: "
              f"{resumo['aceitas']} de {len(plano)} questões aceitas. Arquivos em {pasta}")
        if not ok:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
