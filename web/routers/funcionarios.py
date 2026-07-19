from typing import List

from fastapi import APIRouter, Depends, Form, Request, Response

from app import repositories as repo
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_admin, require_login
from web.templating import templates

router = APIRouter()

SITUACOES = ["Ativo", "Férias", "Afastado"]


def _tecnico_servico_funcao_id():
    funcao = next((f for f in repo.listar_funcoes() if f["nome"] == "Técnico de Serviços"), None)
    return funcao["id"] if funcao else None


@router.get("/funcionarios")
def listar(request: Request, usuario: dict = Depends(require_login)):
    funcionarios = repo.listar_funcionarios()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "funcionarios/list.html",
        {"request": request, "usuario": usuario, "funcionarios": funcionarios, "csrf_token": token},
    )


@router.get("/funcionarios/novo")
def form_novo(request: Request, usuario: dict = Depends(require_admin)):
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/funcionario_form.html",
        {
            "request": request, "csrf_token": token, "funcionario": None, "erro": None,
            "funcoes": repo.listar_funcoes(), "situacoes": SITUACOES, "horarios": repo.listar_horarios(),
            "horarios_elegiveis_ids": [], "tecnico_servico_funcao_id": _tecnico_servico_funcao_id(),
        },
    )


@router.get("/funcionarios/{funcionario_id}/editar")
def form_editar(funcionario_id: int, request: Request, usuario: dict = Depends(require_admin)):
    funcionario = repo.obter_funcionario(funcionario_id)
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/funcionario_form.html",
        {
            "request": request, "csrf_token": token, "funcionario": funcionario, "erro": None,
            "funcoes": repo.listar_funcoes(), "situacoes": SITUACOES, "horarios": repo.listar_horarios(),
            "horarios_elegiveis_ids": repo.listar_horarios_elegiveis(funcionario_id),
            "tecnico_servico_funcao_id": _tecnico_servico_funcao_id(),
        },
    )


def _dados_do_form(nome, matricula, funcao_id, data_admissao, situacao, participa_rodizio, pode_abrir,
                    pode_fechar, observacoes, horario_preferencial_id, horarios_elegiveis):
    return {
        "nome": nome.strip(),
        "matricula": matricula.strip() or None,
        "funcao_id": funcao_id,
        "data_admissao": data_admissao or None,
        "situacao": situacao,
        "participa_rodizio": participa_rodizio,
        "pode_abrir": pode_abrir,
        "pode_fechar": pode_fechar,
        "observacoes": observacoes.strip() or None,
        "horario_preferencial_id": None if participa_rodizio else (horario_preferencial_id or None),
        "horarios_elegiveis": horarios_elegiveis if participa_rodizio else [],
    }


@router.post("/funcionarios", dependencies=[Depends(check_csrf)])
def criar(
    request: Request,
    nome: str = Form(...),
    matricula: str = Form(""),
    funcao_id: int = Form(...),
    data_admissao: str = Form(""),
    situacao: str = Form("Ativo"),
    participa_rodizio: bool = Form(False),
    pode_abrir: bool = Form(False),
    pode_fechar: bool = Form(False),
    observacoes: str = Form(""),
    horario_preferencial_id: str = Form(""),
    horarios_elegiveis: List[int] = Form([]),
    usuario: dict = Depends(require_admin),
):
    if not nome.strip():
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/funcionario_form.html",
            {
                "request": request, "csrf_token": token, "funcionario": None,
                "erro": "Informe um nome.", "funcoes": repo.listar_funcoes(), "situacoes": SITUACOES,
                "horarios": repo.listar_horarios(), "horarios_elegiveis_ids": horarios_elegiveis,
                "tecnico_servico_funcao_id": _tecnico_servico_funcao_id(),
            },
            status_code=400,
        )
    dados = _dados_do_form(
        nome, matricula, funcao_id, data_admissao, situacao,
        participa_rodizio, pode_abrir, pode_fechar, observacoes,
        int(horario_preferencial_id) if horario_preferencial_id else None,
        horarios_elegiveis,
    )
    repo.criar_funcionario(dados, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcionarios"})


@router.put("/funcionarios/{funcionario_id}", dependencies=[Depends(check_csrf)])
def editar(
    funcionario_id: int,
    request: Request,
    nome: str = Form(...),
    matricula: str = Form(""),
    funcao_id: int = Form(...),
    data_admissao: str = Form(""),
    situacao: str = Form("Ativo"),
    participa_rodizio: bool = Form(False),
    pode_abrir: bool = Form(False),
    pode_fechar: bool = Form(False),
    observacoes: str = Form(""),
    horario_preferencial_id: str = Form(""),
    horarios_elegiveis: List[int] = Form([]),
    usuario: dict = Depends(require_admin),
):
    if not nome.strip():
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/funcionario_form.html",
            {
                "request": request, "csrf_token": token,
                "funcionario": {"id": funcionario_id, "nome": nome, "funcao_id": funcao_id},
                "erro": "Informe um nome.", "funcoes": repo.listar_funcoes(), "situacoes": SITUACOES,
                "horarios": repo.listar_horarios(), "horarios_elegiveis_ids": horarios_elegiveis,
                "tecnico_servico_funcao_id": _tecnico_servico_funcao_id(),
            },
            status_code=400,
        )
    dados = _dados_do_form(
        nome, matricula, funcao_id, data_admissao, situacao,
        participa_rodizio, pode_abrir, pode_fechar, observacoes,
        int(horario_preferencial_id) if horario_preferencial_id else None,
        horarios_elegiveis,
    )
    repo.atualizar_funcionario(funcionario_id, dados, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcionarios"})


@router.delete("/funcionarios/{funcionario_id}", dependencies=[Depends(check_csrf)])
def excluir(funcionario_id: int, usuario: dict = Depends(require_admin)):
    repo.excluir_funcionario(funcionario_id, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcionarios"})
