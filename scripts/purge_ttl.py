# scripts/purge_ttl.py — purge de retenção conforme config/ttl.yaml
# Agendar: 0 3 * * *  (cron diário 03:00)
import sys
from pathlib import Path

import psycopg2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db.config import get_dsn  # noqa: E402

LOTE = 1000


def purge(dry_run: bool = False) -> dict:
    cfg_path = Path(__file__).resolve().parent.parent / "config" / "ttl.yaml"
    cfg = yaml.safe_load(cfg_path.read_text())
    conn = psycopg2.connect(get_dsn())
    removidos = {}
    try:
        with conn.cursor() as cur:
            for nome, item in cfg.items():
                condicao = f"{item['coluna']} < NOW() - (%s || ' days')::interval"
                cur.execute(f"SELECT COUNT(*) FROM {item['tabela']} WHERE {condicao}",
                            (str(item["ttl_dias"]),))
                removidos[nome] = cur.fetchone()[0]
                if dry_run:
                    continue
                # Lotes pequenos evitam transação longa e inchaço de tabela.
                while True:
                    cur.execute(
                        f"DELETE FROM {item['tabela']} WHERE ctid IN ("
                        f"SELECT ctid FROM {item['tabela']} WHERE {condicao} LIMIT {LOTE}"
                        f")",
                        (str(item["ttl_dias"]),),
                    )
                    conn.commit()
                    if cur.rowcount == 0:
                        break
    finally:
        conn.close()
    return removidos


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    resultado = purge(dry_run=dry)
    modo = "DRY-RUN (expirados)" if dry else "REMOVIDOS"
    for nome, n in resultado.items():
        print(f"{nome}: {n} [{modo}]")
