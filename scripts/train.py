"""Treina os 3 modelos, escolhe pelo recall de alto risco e salva o artefato.

Uso: python scripts/train.py
Lê o caminho de saída de GUARDIA_MODEL_PATH (padrão models/risk_model.joblib).
"""
from pathlib import Path

from guardia.config import get_settings
from guardia.ml.data import load_dataset
from guardia.ml.train import save_artifact, train_and_select


def main() -> None:
    s = get_settings()
    df, rep = load_dataset(Path("data/raw/maternal_health_risk.csv"))
    print(f"Linhas: {rep.n_raw} brutas → {rep.n_unique} únicas → {len(df)} válidas "
          f"({rep.n_invalid} com frequência cardíaca impossível)")
    r = train_and_select(df)
    print("\nValidação cruzada (5 folds, só no treino):")
    print(r.cv_table.round(3).to_string(index=False))
    print(f"\nEscolhido: {r.best_name}")
    print(f"Teste — recall alto risco: {r.test_report['high risk']['recall']:.3f} | "
          f"F1 macro: {r.test_report['macro avg']['f1-score']:.3f}")
    save_artifact(r, rep, s.model_path)
    print(f"Artefato: {s.model_path}")


if __name__ == "__main__":
    main()
