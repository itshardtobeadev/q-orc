"""Verificação persistente compartilhada por envelopes cifrados em SQLite."""

from qorc.business.model.erros import FalhaArmazenamento


def validar_verificador(conexao, codificador, criar=False):
    linha = conexao.execute(
        "SELECT valor FROM verificador_workflows WHERE singleton = 1"
    ).fetchone()
    if linha is None:
        tabelas = {
            r[0]
            for r in conexao.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        possui_dados = any(
            conexao.execute(f"SELECT EXISTS (SELECT 1 FROM {tabela})").fetchone()[0]
            for tabela in ("workflows", "jobs")
            if tabela in tabelas
        )
        if possui_dados:
            raise FalhaArmazenamento("falha no armazenamento")
        if criar:
            cursor = conexao.execute(
                "INSERT INTO verificador_workflows(singleton, valor) VALUES (1, ?)",
                (codificador.criar_verificador(),),
            )
            if cursor.rowcount != 1:
                raise FalhaArmazenamento("falha no armazenamento")
        return
    codificador.verificar_chave(linha[0])
