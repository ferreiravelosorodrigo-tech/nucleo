import unittest

from nucleo.contrato import Dominio

METODOS = {
    "descrever": lambda self: "d",
    "validar": lambda self, codigo: None,
    "avaliar": lambda self, codigos, contexto: [],
    "resumir": lambda self, resultado: "r",
    "melhor": lambda self, a, b: False,
}


class TesteContrato(unittest.TestCase):
    def test_classe_abstrata_nao_instancia(self):
        with self.assertRaises(TypeError):
            Dominio()

    def test_falta_de_qualquer_um_dos_5_impede_instanciar(self):
        for falta in METODOS:
            with self.subTest(falta=falta):
                corpo = {k: v for k, v in METODOS.items() if k != falta}
                with self.assertRaises(TypeError):
                    type("Incompleto", (Dominio,), corpo)()

    def test_com_os_5_instancia(self):
        self.assertIsInstance(type("Completo", (Dominio,), dict(METODOS))(), Dominio)


if __name__ == "__main__":
    unittest.main()
