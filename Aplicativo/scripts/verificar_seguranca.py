"""Somente bancos temporários e dados fictícios. Inclui o caminho de migração da versão 0.3."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts import banco_local as bd, protecao as seg, acessibilidade, teclado
from scripts.exemplos_setores import estoque


class Seguranca(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.arquivo = self.pasta / "teste.db"
        self.banco = bd.BancoLocal(self.arquivo)
        self.enterContext(patch.object(bd, "CAMINHO", self.arquivo))
        self.enterContext(patch.object(acessibilidade, "AJUSTES", self.pasta / "ajustes.json"))

    def legado(self):
        # Simula um histórico da edição anterior no formato SQLite tradicional.
        with closing(sqlite3.connect(self.arquivo)) as con:
            with con:
                bd._iniciar(con)
                con.execute("UPDATE configuracoes SET modo='Automático'")
                con.execute("""INSERT INTO importacoes VALUES
                     (1,1,'Loja de papelaria','Estoque','2025-01-01','2025-01-01','Importado',1,'{}')""")
                con.execute("INSERT INTO dados_originais VALUES (1,0,0,?)", ('["Amostra secreta 0007"]',))
        return self.arquivo.read_bytes()

    def test_migracao(self):
        bruto = self.legado()
        self.assertEqual(self.banco.situacao(), "Antigo")
        with self.assertRaises(bd.ErroBanco):
            self.banco.configurar("Automático")
        self.assertEqual(self.arquivo.read_bytes(), bruto)
        reserva = self.banco.proteger()
        self.assertEqual(self.banco.modo(), "Automático")
        self.assertEqual(self.banco.listar()[0]["nome"], "Loja de papelaria")
        for arq in (reserva,self.arquivo):
            pacote=arq.read_bytes()
            self.assertNotIn(b"Loja de papelaria",pacote)
            self.assertNotIn(b"Amostra secreta",pacote)
            self.assertEqual(seg.abrir(pacote),bruto)
            self.assertEqual(self.banco.conferir_backup(arq),1)
        with self.assertRaises(bd.ErroBanco):
            self.banco.proteger()

    def test_restaurar(self):
        self.legado()
        self.banco.proteger()
        reserva = self.pasta/"seguro.tapbak"
        self.banco.backup(reserva)
        self.banco.excluir(1)
        self.assertEqual(self.banco.listar(),[])
        anterior = self.banco.restaurar(reserva)
        self.assertEqual(len(self.banco.listar()),1)
        self.assertEqual(self.banco.conferir_backup(anterior),0)
        novo = bd.BancoLocal(self.pasta/"nova pasta"/"nova.db")
        novo.restaurar(reserva)
        self.assertEqual(novo.listar(),self.banco.listar())
        with self.assertRaises(bd.ErroBanco):
            novo.backup(reserva)

    def test_falha_na_gravacao(self):
        original = self.legado()
        with patch.object(seg.os,"replace",side_effect=PermissionError), self.assertRaises(bd.ErroBanco):
            self.banco.proteger()
        self.assertEqual(original,self.arquivo.read_bytes())
        self.banco.proteger()
        cifrado = self.arquivo.read_bytes()
        with patch.object(seg,"selar",side_effect=seg.ErroProtecao("Falha simulada")), self.assertRaises(bd.ErroBanco):
            self.banco.configurar("Desativado")
        self.assertEqual(cifrado,self.arquivo.read_bytes())
        self.assertEqual(self.banco.modo(),"Automático")

    def test_conta_indisponivel_e_copia_incompleta(self):
        self.banco.configurar("Manual")
        original = self.arquivo.read_bytes()
        with patch.object(seg,"_dpapi",side_effect=seg.ErroProtecao("Perfil indisponível")):
            with self.assertRaises(bd.ErroBanco):
                self.banco.configurar("Automático")
        incompleto = self.pasta/"interrompido.tapbak"
        incompleto.write_bytes(original[:100])
        with self.assertRaises(bd.ErroBanco):
            self.banco.restaurar(incompleto)
        self.assertEqual(self.arquivo.read_bytes(),original)
        self.assertEqual(self.banco.modo(),"Manual")

    def test_arquivos(self):
        for tipo in (".xlsx",".csv",".html"):
            origem = self.pasta/("teste"+tipo)
            if tipo==".xlsx":
                estoque().to_excel(origem,index=False)
            else:
                origem.write_text("exemplo fictício",encoding="utf8")
            original = origem.read_bytes()
            pacote = self.pasta/(tipo+".tap")
            seg.proteger_documento(origem,pacote)
            self.assertEqual(origem.read_bytes(),original)
            self.assertNotIn(original,pacote.read_bytes())
            ext, dados = seg.ler_documento(pacote)
            self.assertEqual(ext,tipo)
            destino = self.pasta/("novo"+tipo)
            seg.salvar_documento(destino,ext,dados)
            self.assertEqual(destino.read_bytes(),original)
            with self.assertRaises(FileExistsError):
                seg.salvar_documento(origem,ext,dados)
            with self.assertRaises(seg.ErroProtecao):
                seg.abrir(pacote.read_bytes())

    def test_janela_migracao(self):
        original = self.legado()
        with patch("tkinter.messagebox.showinfo"), patch("tkinter.messagebox.askyesno",return_value=False) as optar:
            raiz=app.AplicativoPlanilhas()
            erros=[]
            raiz.report_callback_exception=lambda *args: erros.append(str(args[1]))
            try:
                raiz.attributes("-alpha",0)
                raiz.update()
                self.assertEqual(raiz.historico.modo,"Desativado")
                janela=raiz.abrir_historico()
                janela.update()
                botoes={c.cget("text"):c for c in teclado._ordem(janela) if isinstance(c,app.ctk.CTkButton)}
                botoes["Proteger histórico"].invoke()
                self.assertEqual(original,self.arquivo.read_bytes())
                optar.return_value=True
                botoes["Proteger histórico"].invoke()
                self.assertEqual(raiz.historico.modo,"Automático")
                self.assertEqual(self.banco.situacao(),"Protegido")
                botoes["Segurança e cópias"].invoke()
                raiz.update()
                self.assertFalse(erros,erros)
            finally:
                raiz.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
