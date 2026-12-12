from guardia.safety.anonymize import anonymize


def test_cpf():
    r = anonymize("Meu CPF é 123.456.789-00.")
    assert "123.456.789-00" not in r.texto
    assert "[CPF]" in r.texto and r.contagem["CPF"] == 1


def test_phone():
    r = anonymize("Liga no (11) 98765-4321 ou 11 3456-7890")
    assert "98765-4321" not in r.texto and "3456-7890" not in r.texto
    assert r.contagem["TELEFONE"] == 2


def test_email_date_cep():
    r = anonymize("Escreve para ana.souza@gmail.com; aconteceu em 03/11/2026, CEP 01310-100.")
    assert "[EMAIL]" in r.texto and "[DATA]" in r.texto and "[CEP]" in r.texto
    assert "gmail" not in r.texto


def test_name_after_relation_word():
    r = anonymize("meu marido João me ameaçou")
    assert r.texto == "meu marido [NOME] me ameaçou"
    assert r.contagem["NOME"] == 1


def test_name_after_self_introduction_and_common_name():
    r = anonymize("Me chamo Juliana. Ontem a Patrícia viu tudo.")
    assert "Juliana" not in r.texto and "Patrícia" not in r.texto


def test_address():
    r = anonymize("Moro na Rua das Flores, nº 120, perto do mercado.")
    assert "Flores" not in r.texto and "[ENDERECO]" in r.texto


def test_maria_da_penha_law_kept():
    r = anonymize("Ela quer pedir medida pela Lei Maria da Penha.")
    assert "Lei Maria da Penha" in r.texto


def test_text_without_pii_unchanged():
    t = "Ele grita comigo todos os dias e não me deixa sair de casa."
    r = anonymize(t)
    assert r.texto == t and sum(r.contagem.values()) == 0


def test_full_name_surnames_masked():
    r = anonymize("Meu nome é Maria da Silva e meu marido João Pereira dos Santos me bate. Ele mora com o Carlos.")
    assert "Silva" not in r.texto and "Pereira" not in r.texto and "Santos" not in r.texto
    assert "Meu nome é [NOME]" in r.texto and "meu marido [NOME] me bate" in r.texto


def test_surname_rule_keeps_law_and_sentence_start():
    r = anonymize("Meu marido Ricardo. Depois disso procurei ajuda pela Lei Maria da Penha.")
    assert "Depois disso" in r.texto and "Lei Maria da Penha" in r.texto
