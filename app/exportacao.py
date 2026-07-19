"""
Exportação da escala gerada para PDF e Excel — visual alinhado à marca
ScaleFlow (cabeçalho preto, destaques em vermelho).

A escala é organizada por SEMANA (segunda a sábado): cada semana vira uma
tabela própria, todas empilhadas no mesmo documento, em retrato (a tabela
semanal é estreita — 7 colunas — cabe tranquilo em retrato, diferente da
antiga grade dia-a-dia que precisava de paisagem).
"""
from collections import defaultdict
from datetime import date, datetime

from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Flowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from app.config import APP_NAME, RESOURCES_DIR
from app.escala_generator import obter_grade_escala, obter_escala_por_id

BLACK_HEX = "111111"
GRAY_HEX = "C8CDD5"
LIGHT_HEX = "F5F6F8"
RED_HEX = "E31B23"

COLUNAS = ["Função", "Nome", "Entrada", "Saída", "Entrada", "Saída", "Observação"]
BANNER_PATH = RESOURCES_DIR / "banner_pdf.png"
LARGURA_SEMANA = [3.0 * cm, 2.6 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 4.1 * cm]
LARGURA_TABELA = sum(LARGURA_SEMANA, 0)

# Nomes de função abreviados só pra exportação (a tabela é estreita) — mesma
# abreviação que já era usada no modelo manual anterior.
FUNCAO_ABREVIADA = {
    "Assistente Administrativo": "Assist. Adm",
    "Consultor Técnico Linha Leve": "Consultor LL",
    "Consultor Técnico Linha Pesada": "Consultor LP",
    "Técnico de Serviços": "Tec. Serviços",
    "Menor Aprendiz": "Aprendiz",
    "Auxiliar de Estoque": "Aux. Estoque",
}


def _abreviar_funcao(nome):
    return FUNCAO_ABREVIADA.get(nome, nome)


def _rotulo_semana(semana_inicio, semana_fim):
    di, mi = semana_inicio[8:10], semana_inicio[5:7]
    df, mf = semana_fim[8:10], semana_fim[5:7]
    return f"Horários de {di}/{mi} Até {df}/{mf}"


def _montar_semanas(escala_id):
    """[(rotulo, [linhas_da_semana...]), ...] em ordem cronológica."""
    registros = obter_grade_escala(escala_id)
    por_semana = defaultdict(list)
    for r in registros:
        por_semana[(r["semana_inicio"], r["semana_fim"])].append(r)

    semanas = []
    for (inicio, fim) in sorted(por_semana.keys()):
        semanas.append((_rotulo_semana(inicio, fim), por_semana[(inicio, fim)]))
    return semanas


class _Banner(Flowable):
    """Banner de cabeçalho do PDF, com os cantos arredondados recortados
    direto no canvas (Table/Image do reportlab não arredondam sozinhos)."""

    def __init__(self, largura, raio=0.25 * cm):
        super().__init__()
        with PILImage.open(BANNER_PATH) as im:
            w, h = im.size
        self.width = largura
        self.height = largura * h / w
        self.raio = raio
        self.hAlign = "CENTER"

    def wrap(self, avail_width, avail_height):
        return (self.width, self.height)

    def draw(self):
        self.canv.saveState()
        caminho = self.canv.beginPath()
        caminho.roundRect(0, 0, self.width, self.height, self.raio)
        self.canv.clipPath(caminho, stroke=0, fill=0)
        self.canv.drawImage(
            str(BANNER_PATH), 0, 0, width=self.width, height=self.height, mask="auto",
        )
        self.canv.restoreState()


def _periodo_fmt(escala):
    di = date.fromisoformat(escala["data_inicio"]).strftime("%d/%m/%Y")
    df = date.fromisoformat(escala["data_fim"]).strftime("%d/%m/%Y")
    return f"{di} a {df}"


def exportar_pdf(escala_id, caminho):
    escala = obter_escala_por_id(escala_id)
    semanas = _montar_semanas(escala_id)
    periodo = _periodo_fmt(escala)

    doc = SimpleDocTemplate(
        caminho, pagesize=A4, topMargin=0.5 * cm, bottomMargin=0.8 * cm,
        leftMargin=1.2 * cm, rightMargin=1.2 * cm,
        title=f"{APP_NAME} — Escala {periodo}",
        author=APP_NAME,
    )
    styles = getSampleStyleSheet()
    titulo_style = ParagraphStyle(
        "TituloEscala", parent=styles["Title"], alignment=TA_CENTER, fontSize=13,
    )
    # Texto simples em célula de Table do reportlab NÃO quebra linha — precisa
    # de Paragraph pra estourar dentro da largura da coluna em vez de vazar
    # por cima da coluna vizinha (era o caso de "Assistente Administrativo").
    celula_style = ParagraphStyle(
        "Celula", parent=styles["Normal"], fontSize=7.5, leading=8.5, alignment=TA_CENTER,
    )
    celula_negrito_style = ParagraphStyle(
        "CelulaNegrito", parent=celula_style, fontName="Helvetica-Bold"
    )

    def _p(texto, negrito=False):
        return Paragraph(texto or "", celula_negrito_style if negrito else celula_style)

    elementos = []
    if BANNER_PATH.exists():
        elementos.append(_Banner(LARGURA_TABELA))
        elementos.append(Spacer(1, 4))
    elementos.append(Paragraph(f"Escala {periodo}", titulo_style))
    elementos.append(Spacer(1, 6))

    for rotulo, linhas in semanas:
        dados = [[rotulo, "", "", "", "", "", ""], COLUNAS]
        estilos_extra = [
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{BLACK_HEX}")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]

        for idx, r in enumerate(linhas, start=2):
            if r["folga"]:
                dados.append([
                    _p(_abreviar_funcao(r["funcao_nome"])), _p(r["funcionario_nome"]),
                    _p("FÉRIAS", negrito=True), "", "", "", _p(r["observacao"]),
                ])
                estilos_extra.append(("SPAN", (2, idx), (5, idx)))
                estilos_extra.append(("ALIGN", (2, idx), (5, idx), "CENTER"))
            elif r["entrada"]:
                dados.append([
                    _p(_abreviar_funcao(r["funcao_nome"])), _p(r["funcionario_nome"]),
                    _p(r["entrada"]), _p(r["saida_almoco"]), _p(r["retorno_almoco"]), _p(r["saida"]),
                    _p(r["observacao"] or "-"),
                ])
            else:
                dados.append([
                    _p(_abreviar_funcao(r["funcao_nome"])), _p(r["funcionario_nome"]),
                    _p("-"), _p("-"), _p("-"), _p("-"), _p(r["observacao"] or "-"),
                ])

        tabela = Table(dados, colWidths=LARGURA_SEMANA, repeatRows=0)
        tabela.setStyle(TableStyle([
            ("FONTSIZE", (0, 1), (-1, -1), 7.5),
            ("GRID", (0, 1), (-1, -1), 0.4, colors.HexColor(f"#{GRAY_HEX}")),
            ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor(f"#{LIGHT_HEX}")),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, colors.HexColor(f"#{LIGHT_HEX}")]),
            *estilos_extra,
        ]))
        elementos.append(tabela)
        elementos.append(Spacer(1, 5))

    elementos.append(Paragraph(
        f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles["Normal"]
    ))

    doc.build(elementos)
    return caminho


def exportar_excel(escala_id, caminho):
    escala = obter_escala_por_id(escala_id)
    semanas = _montar_semanas(escala_id)

    wb = Workbook()
    ws = wb.active
    # Nome de aba do Excel não aceita "/" e tem limite de 31 caracteres —
    # por isso o formato dd-mm em vez de dd/mm/aaaa aqui.
    di = date.fromisoformat(escala["data_inicio"]).strftime("%d-%m")
    df = date.fromisoformat(escala["data_fim"]).strftime("%d-%m")
    ws.title = f"Escala {di} a {df}"
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1

    header_fill = PatternFill(start_color=BLACK_HEX, end_color=BLACK_HEX, fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    coluna_fill = PatternFill(start_color=LIGHT_HEX, end_color=LIGHT_HEX, fill_type="solid")
    borda = Border(*(Side(style="thin", color=GRAY_HEX) for _ in range(4)))
    centro = Alignment(horizontal="center", vertical="center")

    linha_atual = 1
    for rotulo, linhas in semanas:
        ws.merge_cells(start_row=linha_atual, start_column=1, end_row=linha_atual, end_column=7)
        titulo_cell = ws.cell(row=linha_atual, column=1, value=rotulo)
        titulo_cell.fill = header_fill
        titulo_cell.font = header_font
        titulo_cell.alignment = centro
        linha_atual += 1

        for col, nome_col in enumerate(COLUNAS, start=1):
            cell = ws.cell(row=linha_atual, column=col, value=nome_col)
            cell.fill = coluna_fill
            cell.font = Font(bold=True)
            cell.alignment = centro
            cell.border = borda
        linha_atual += 1

        for r in linhas:
            if r["folga"]:
                cell_funcao = ws.cell(row=linha_atual, column=1, value=_abreviar_funcao(r["funcao_nome"]))
                cell_funcao.border = borda
                cell_funcao.alignment = centro
                cell_nome = ws.cell(row=linha_atual, column=2, value=r["funcionario_nome"])
                cell_nome.border = borda
                cell_nome.alignment = centro
                ws.merge_cells(start_row=linha_atual, start_column=3, end_row=linha_atual, end_column=6)
                ferias_cell = ws.cell(row=linha_atual, column=3, value="FÉRIAS")
                ferias_cell.alignment = centro
                ferias_cell.font = Font(bold=True)
                for col in range(3, 7):
                    ws.cell(row=linha_atual, column=col).border = borda
                obs_cell = ws.cell(row=linha_atual, column=7, value=r["observacao"] or "")
                obs_cell.border = borda
            else:
                valores = [
                    _abreviar_funcao(r["funcao_nome"]), r["funcionario_nome"],
                    r["entrada"] or "-", r["saida_almoco"] or "-",
                    r["retorno_almoco"] or "-", r["saida"] or "-",
                    r["observacao"] or "-",
                ]
                for col, valor in enumerate(valores, start=1):
                    cell = ws.cell(row=linha_atual, column=col, value=valor)
                    cell.border = borda
                    cell.alignment = centro
            linha_atual += 1

        linha_atual += 1  # linha em branco entre semanas

    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 18
    for col in ("C", "D", "E", "F"):
        ws.column_dimensions[col].width = 10
    ws.column_dimensions["G"].width = 22

    wb.save(caminho)
    return caminho
