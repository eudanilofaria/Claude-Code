"""
Gerador de mensagens de cobrança para revendedoras com pagamentos em atraso.

Como usar:
  1. Exporte sua planilha "GESTAO_FINAL" como CSV (Arquivo > Fazer download > CSV)
  2. Coloque o arquivo CSV na mesma pasta deste script
  3. Ajuste as constantes de CONFIGURAÇÃO abaixo conforme os nomes das suas colunas
  4. Execute: python cobranca_whatsapp.py

O script gera o arquivo 'mensagens_cobranca.txt' pronto para copiar no WhatsApp.
"""

import csv
import sys
from datetime import datetime, date

# ─────────────────────────────────────────────
#  CONFIGURAÇÃO — ajuste conforme sua planilha
# ─────────────────────────────────────────────

ARQUIVO_CSV = "GESTAO_FINAL.csv"          # Nome do arquivo CSV exportado

# Nomes exatos das colunas no seu CSV (case-sensitive):
COLUNA_NOME       = "Nome"                # Nome da revendedora
COLUNA_DATA       = "Data de Fechamento"  # Data do fechamento/vencimento
COLUNA_VALOR      = "Valor Pendente"      # Valor em aberto (ex: 1500.00 ou R$ 1.500,00)
COLUNA_TELEFONE   = "Telefone"            # (opcional) Deixe "" para ignorar

# Formatação de data no CSV (exemplos: %d/%m/%Y  |  %Y-%m-%d  |  %d-%m-%Y):
FORMATO_DATA = "%d/%m/%Y"

# Dias de atraso mínimo para incluir na cobrança:
DIAS_LIMITE = 30

# Separador de campos do CSV (geralmente ',' ou ';'):
SEPARADOR_CSV = ","

# ─────────────────────────────────────────────


def limpar_valor(texto: str) -> float:
    """Converte '1.500,75' ou 'R$ 1500.75' para float."""
    texto = texto.strip()
    texto = texto.replace("R$", "").replace(" ", "")
    # Formato brasileiro: 1.500,75
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return 0.0


def formatar_valor(valor: float) -> str:
    """Formata float para 'R$ 1.500,75'."""
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def calcular_atraso(data_str: str) -> int | None:
    """Retorna dias de atraso (positivo) ou None se data inválida/futura."""
    try:
        data_venc = datetime.strptime(data_str.strip(), FORMATO_DATA).date()
        delta = (date.today() - data_venc).days
        return delta if delta > 0 else None
    except ValueError:
        return None


def gerar_mensagem(nome: str, valor: float, dias: int, telefone: str = "") -> str:
    """Gera mensagem de cobrança personalizada para WhatsApp."""

    valor_fmt = formatar_valor(valor)
    data_hoje = date.today().strftime("%d/%m/%Y")

    if dias <= 45:
        urgencia = "Gostaríamos de lembrar que"
        encerramento = (
            "Pedimos que regularize o quanto antes para evitar restrições no seu cadastro."
        )
    elif dias <= 90:
        urgencia = "Informamos que"
        encerramento = (
            "É imprescindível que entre em contato *hoje* para regularizarmos a situação "
            "e evitar medidas adicionais de cobrança."
        )
    else:
        urgencia = "Comunicamos formalmente que"
        encerramento = (
            "Esta é uma notificação formal. Caso não haja regularização em *48 horas*, "
            "o caso será encaminhado para cobrança jurídica."
        )

    cabecalho_tel = f"\n📱 Contato: {telefone}" if telefone else ""

    return f"""━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
👤 *{nome.strip().upper()}*{cabecalho_tel}
⏳ Atraso: *{dias} dias* | 📅 Ref.: {data_hoje}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Olá, *{nome.strip()}*! Tudo bem?

{urgencia} identificamos um pagamento em aberto no valor de *{valor_fmt}*, com *{dias} dias de atraso*.

{encerramento}

Para sua comodidade, aceitamos as seguintes formas de pagamento:
  • PIX
  • Transferência bancária
  • Boleto (solicite pelo WhatsApp)

Qualquer dúvida, estamos à disposição. 🙏
"""


def processar_csv(caminho: str) -> list[dict]:
    """Lê o CSV e retorna lista de revendedoras com atraso > DIAS_LIMITE."""
    inadimplentes = []

    try:
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=SEPARADOR_CSV)

            colunas = reader.fieldnames or []
            obrigatorias = [COLUNA_NOME, COLUNA_DATA, COLUNA_VALOR]
            faltando = [c for c in obrigatorias if c not in colunas]
            if faltando:
                print(f"\n❌ Colunas não encontradas no CSV: {faltando}")
                print(f"   Colunas disponíveis: {colunas}")
                print("   Ajuste as constantes no topo do script.")
                sys.exit(1)

            for i, linha in enumerate(reader, start=2):
                nome  = linha.get(COLUNA_NOME, "").strip()
                data  = linha.get(COLUNA_DATA, "").strip()
                valor = linha.get(COLUNA_VALOR, "").strip()
                tel   = linha.get(COLUNA_TELEFONE, "").strip() if COLUNA_TELEFONE else ""

                if not nome or not data or not valor:
                    continue  # linha incompleta, ignora

                dias = calcular_atraso(data)
                if dias is None:
                    continue  # data futura ou inválida

                if dias > DIAS_LIMITE:
                    inadimplentes.append({
                        "nome": nome,
                        "valor": limpar_valor(valor),
                        "dias": dias,
                        "telefone": tel,
                        "linha_csv": i,
                    })

    except FileNotFoundError:
        print(f"\n❌ Arquivo '{caminho}' não encontrado.")
        print("   Coloque o CSV na mesma pasta do script e ajuste ARQUIVO_CSV.")
        sys.exit(1)

    # Ordena do mais atrasado para o menos
    inadimplentes.sort(key=lambda x: x["dias"], reverse=True)
    return inadimplentes


def salvar_mensagens(inadimplentes: list[dict], saida: str = "mensagens_cobranca.txt"):
    total_revendedoras = len(inadimplentes)
    total_valor = sum(r["valor"] for r in inadimplentes)

    with open(saida, "w", encoding="utf-8") as f:
        # Cabeçalho do relatório
        f.write("=" * 50 + "\n")
        f.write("  RELATÓRIO DE COBRANÇAS — GESTAO_FINAL\n")
        f.write(f"  Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
        f.write("=" * 50 + "\n")
        f.write(f"  Revendedoras em atraso (>{DIAS_LIMITE} dias): {total_revendedoras}\n")
        f.write(f"  Valor total inadimplente: {formatar_valor(total_valor)}\n")
        f.write("=" * 50 + "\n\n")

        # Índice rápido
        f.write("📋 ÍNDICE\n")
        for idx, r in enumerate(inadimplentes, 1):
            f.write(
                f"  {idx:>3}. {r['nome']:<30} "
                f"{formatar_valor(r['valor']):>12}  "
                f"({r['dias']} dias)\n"
            )
        f.write("\n" + "═" * 50 + "\n")
        f.write("  MENSAGENS PARA WHATSAPP\n")
        f.write("  (copie cada bloco separadamente)\n")
        f.write("═" * 50 + "\n\n")

        # Mensagens individuais
        for r in inadimplentes:
            msg = gerar_mensagem(r["nome"], r["valor"], r["dias"], r["telefone"])
            f.write(msg)
            f.write("\n")

    print(f"\n✅ {total_revendedoras} mensagens salvas em '{saida}'")
    print(f"   Valor total em atraso: {formatar_valor(total_valor)}")


def main():
    print(f"\n🔍 Lendo '{ARQUIVO_CSV}'...")
    inadimplentes = processar_csv(ARQUIVO_CSV)

    if not inadimplentes:
        print(f"✅ Nenhuma revendedora com atraso superior a {DIAS_LIMITE} dias.")
        return

    print(f"⚠️  {len(inadimplentes)} revendedoras em atraso encontradas.")
    salvar_mensagens(inadimplentes)


if __name__ == "__main__":
    main()
