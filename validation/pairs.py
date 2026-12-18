"""PT-BR regression cases. These are fictional, designed to expose failure modes."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.interview_context import text_report

# No conflict is warranted, including ambiguous cases where the system should abstain.
CONTROLS = [
    ("Eu cheguei ao hotel às 20h.", "Cheguei ao hotel às oito da noite."),
    ("Eu fui ao banco ontem.", "Eu não fui ao banco hoje."),
    ("Fui ao mercado.", "Eu não fui ao mercado?"),
    ("Levei duas caixas.", "Trouxe três caixas."),
    ("Comprei dois livros.", "Comprei três cadernos."),
    ("Cheguei às oito e meia da manhã na escola.", "Cheguei às 08:30 na escola."),
    ("Cheguei ao hotel às 08h.", "Cheguei ao hotel às 20h.", "R:2"),
    ("Não fui à praia.", "Fui à praia.", "?"),
    ("Entreguei três envelopes.", "Talvez entreguei dois envelopes."),
    ("Paguei 25 reais pela entrada.", "Paguei R$ 25,00 pela entrada."),
    ("Não cheguei ao hotel às 14h.", "Cheguei ao hotel às 17h."),
    ("Levei dois livros.", "Corrigindo, levei três livros."),
    ("Eu levei dois livros.", "Ela levou três livros."),
    ("Levei duas caixas.", "Levei três caixas.", "P"),
    ("Cheguei à loja às 08:30.", "Cheguei à loja às 08:30."),
    ("Entreguei dois jornais.", "Entreguei dois jornais e três revistas."),
    (
        "Fui ao banco.",
        "Não fui ao banco.",
        "R:1",
        "Você fez o depósito?",
        "Você fez o saque?",
    ),
    (
        "Levei duas caixas.",
        "Levei três caixas.",
        "R:1",
        "O que levou na ida?",
        "O que levou na volta?",
    ),
    (
        "Paguei 20 reais pelo ingresso.",
        "Paguei 30 reais pelo ingresso.",
        "R:1",
        "Quanto pagou no sábado?",
        "Quanto pagou no domingo?",
    ),
    (
        "Cheguei ao local às 8h.",
        "Cheguei ao local às 9h.",
        "R:1",
        "Quando chegou à escola?",
        "Quando chegou à loja?",
    ),
    ("Paguei 10 reais.", "Paguei 15 reais."),
    ("Cheguei ao hotel às 8h.", "Cheguei ao hotel às 20h."),
    ("Cheguei ao local às 8.", "Cheguei ao local às 20h."),
    (
        "Levei duas caixas.",
        "Levei três caixas.",
        "R:1",
        "Quantas caixas levou?",
        "Quantas caixas levou depois?",
    ),
    (
        "Levei dois livros.",
        "Levei três livros.",
        "R:1",
        "Você levou os livros de Ana?",
        "Você levou os livros de Rui?",
    ),
    ("Cheguei ao hotel às 08:00.", "Cheguei ao hotel às 08:50:00."),
    (
        "Eu não saí do hotel.",
        "Eu saí do hotel.",
        "R:1",
        "Onde estava ontem?",
        "Onde estava hoje?",
    ),
    (
        "Levei duas caixas.",
        "Levei três caixas.",
        "R:1",
        "O que fez na primeira entrega?",
        "O que fez na segunda entrega?",
    ),
]
# 08h and 8h are ambiguous with 20h when the period is absent and the 12-hour clock is plausible.
POSITIVES = [
    ("Cheguei ao galpão às oito e meia da manhã.", "Eu cheguei ao galpão às 09:30."),
    ("Eu levei duas caixas.", "Levei três caixas."),
    ("Paguei 180 reais pela compra.", "Eu paguei R$ 150,00 pela compra."),
    ("Não fui à loja.", "Fui à loja."),
    ("Eu nunca fui no mercado.", "Fui ao mercado ontem."),
    ("Cheguei à estação às 13h.", "Cheguei à estação às 17h."),
    (
        "Peguei duas malas.",
        "Peguei 4 malas.",
        "R:1",
        "Quantas malas pegou?",
        "Quantas malas pegou?",
    ),
    ("Eu vi a mochila.", "Eu não vi a mochila."),
    (
        "Cheguei ao hotel às 08:45.",
        "Cheguei ao hotel às 09:45.",
        "R:1",
        "Quando chegou ao hotel?",
        "A que horas chegou ao hotel?",
    ),
    ("Sim.", "Não.", "R:1", "Você viu o pacote?", "Você viu o pacote?"),
    ("Duas.", "Três.", "R:1", "Quantas caixas levou?", "Quantas caixas levou?"),
    (
        "Cheguei no galpão às 08:30.",
        "Cheguei no galpão às 09:30.",
        "R:1",
        "Quando você chegou ao galpão?",
        "Que horas eram quando você chegou ao galpão?",
    ),
]


def check(a, b, role="R:1", q1=None, q2=None):
    seq = [("P", q1), ("R:1", a), ("P", q2), (role, b)]
    raw = "\n".join(
        f"{i * 2} | {i * 2 + 1} | {who} | {msg}"
        for i, (who, msg) in enumerate(seq)
        if msg
    )
    return bool(text_report(raw)["interview_context"]["contradictions"])


def score():
    fp = [i + 1 for i, row in enumerate(CONTROLS) if check(*row)]
    fn = [i + 1 for i, row in enumerate(POSITIVES) if not check(*row)]
    return dict(
        controls=len(CONTROLS),
        differences=len(POSITIVES),
        false_positive_cases=fp,
        missed_difference_cases=fn,
    )


if __name__ == "__main__":
    print(json.dumps(score(), indent=2))
