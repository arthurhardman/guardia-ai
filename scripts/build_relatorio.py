"""Gera as figuras do relatório e converte docs/relatorio.md em PDF (via Chrome headless).

Uso: python scripts/build_relatorio.py
Saídas: docs/figuras/*.png, docs/relatorio.html, docs/relatorio.pdf
"""
import json
import shutil
import subprocess
from pathlib import Path

import joblib
import matplotlib
import mistune
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from guardia.config import get_settings  # noqa: E402
from guardia.ml.data import CLASSES, FEATURES, HIGH, load_dataset, split  # noqa: E402
from guardia.ml.predictor import ROTULOS  # noqa: E402

DOCS = Path("docs")
FIG = DOCS / "figuras"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d1d1f; }
h1 { font-size: 20pt; border-bottom: 2px solid #8a2b4a; padding-bottom: 4px; }
h2 { font-size: 14pt; color: #8a2b4a; margin-top: 18px; page-break-after: avoid; }
h3 { font-size: 11.5pt; page-break-after: avoid; }
table { border-collapse: collapse; margin: 8px 0; font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #ccc; padding: 3px 7px; text-align: left; }
th { background: #f4eef0; }
img { max-width: 55%; display: block; margin: 8px auto; page-break-inside: avoid; }
code { background: #f3f3f3; padding: 0 3px; border-radius: 3px; font-size: 9pt; }
pre { background: #f6f6f6; padding: 8px; font-size: 8.5pt; white-space: pre-wrap; }
blockquote { border-left: 4px solid #e0a8b8; margin: 8px 0; padding: 4px 12px; background: #fdf6f8; }
"""


def figuras() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    s = get_settings()
    meta = json.loads((s.model_path.parent / "metadata.json").read_text())
    pipe = joblib.load(s.model_path)
    _, X_te, _, y_te = split(load_dataset(Path("data/raw/maternal_health_risk.csv"))[0])

    # 1) matriz de confusão (teste)
    cm = np.array(meta["confusion"])
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    ax.imshow(cm, cmap="RdPu")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > 20 else "black")
    nomes = ["baixo", "médio", "alto"]
    ax.set_xticks(range(3), nomes); ax.set_yticks(range(3), nomes)
    ax.set_xlabel("previsto"); ax.set_ylabel("real"); ax.set_title(f"{meta['model_name']} — teste (n={cm.sum()})")
    fig.tight_layout(); fig.savefig(FIG / "confusao.png", dpi=160); plt.close(fig)

    # 2) recall × precisão de alto risco por limiar
    p_alto = pipe.predict_proba(X_te)[:, HIGH]
    lims = np.round(np.arange(0.1, 0.81, 0.05), 2)
    rec, prec = [], []
    for t in lims:
        pred = p_alto >= t
        tp = int(((y_te == HIGH) & pred).sum())
        rec.append(tp / max(int((y_te == HIGH).sum()), 1))
        prec.append(tp / max(int(pred.sum()), 1))
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.plot(lims, rec, marker="o", label="recall (alto risco)")
    ax.plot(lims, prec, marker="s", label="precisão (alto risco)")
    ax.axvline(s.high_risk_threshold, ls="--", c="#8a2b4a", label=f"limiar escolhido {s.high_risk_threshold}")
    ax.set_xlabel("limiar de P(alto risco)"); ax.set_ylim(0, 1.05); ax.legend(fontsize=8); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(FIG / "limiar.png", dpi=160); plt.close(fig)

    # 3) importância SHAP média para a classe alto risco
    import shap
    clf = pipe.named_steps["clf"]
    Xt = pipe[:-1].transform(X_te) if len(pipe.steps) > 1 else X_te
    sv = np.asarray(shap.TreeExplainer(clf).shap_values(Xt))
    sv_alto = sv[HIGH] if (sv.ndim == 3 and sv.shape[0] == len(CLASSES)) else sv[:, :, HIGH]
    imp = np.abs(sv_alto).mean(axis=0)
    ordem = np.argsort(imp)
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    ax.barh([ROTULOS[FEATURES[i]] for i in ordem], imp[ordem], color="#c2577a")
    ax.set_xlabel("|SHAP| médio — classe alto risco"); ax.set_title("O que mais pesa para 'alto risco'")
    fig.tight_layout(); fig.savefig(FIG / "shap_alto.png", dpi=160); plt.close(fig)


def pdf() -> Path:
    md = (DOCS / "relatorio.md").read_text(encoding="utf-8")
    corpo = mistune.create_markdown(plugins=["table"])(md)
    html = DOCS / "relatorio.html"
    html.write_text(f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><title>Guardiã AI — Relatório técnico</title>"
                    f"<style>{CSS}</style></head><body>{corpo}</body></html>", encoding="utf-8")
    if not Path(CHROME).exists() and not shutil.which("google-chrome"):
        raise SystemExit("Chrome não encontrado: abra docs/relatorio.html no navegador e imprima como PDF.")
    saida = DOCS / "relatorio.pdf"
    subprocess.run([CHROME if Path(CHROME).exists() else "google-chrome", "--headless", "--disable-gpu",
                    "--no-pdf-header-footer", f"--print-to-pdf={saida.resolve()}", html.resolve().as_uri()],
                   check=True, capture_output=True, timeout=120)
    return saida


if __name__ == "__main__":
    figuras()
    print("PDF:", pdf())
