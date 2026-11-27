# scripts/purge_ttl.py — purge de retenção conforme config/ttl.yaml
# Agendar: 0 3 * * *  (cron diário 03:00)
import sys
from pathlib import Path

import psycopg2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db.config import get_dsn  # noqa: E402


def purge(dry_run: bool = False) -> dict:
    cfg_path = Path(__file__).resolve().parent.parent / "config" / "ttl.yaml"
    cfg = yaml.safe_load(cfg_path.read_text())
    conn = psycopg2.connect(get_dsn())
    removidos = {}
    with conn.cursor() as cur:
        for nome, item in cfg.items():
            cur.execute(
                f"SELECT COUNT(*) FROM {item['tabela']} "
                f"WHERE {item['coluna']} < NOW() - (%s || ' days')::interval",
                (str(item["ttl_dias"]),),
            )
            expirados = cur.fetchone()[0]
            removidos[nome] = expirados
            if not dry_run:
                cur.execute(
                    f"DELETE FROM {item['tabela']} "
                    f"WHERE {item['coluna']} < NOW() - (%s || ' days')::interval",
                    (str(item["ttl_dias"]),),
                )
    conn.commit()
    conn.close()
    return removidos


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    resultado = purge(dry_run=dry)
    modo = "DRY-RUN (expirados)" if dry else "REMOVIDOS"
    for nome, n in resultado.items():
        print(f"{nome}: {n} [{modo}]")
