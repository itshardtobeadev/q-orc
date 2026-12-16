"""Modelo imutável das definições de Workflow."""

from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from uuid import uuid4


class WorkflowInvalido(ValueError):
    """Definição de workflow inválida."""


class WorkflowIndisponivel(LookupError):
    """Workflow ausente ou fora do escopo do titular."""


class ConflitoVersaoWorkflow(ValueError):
    """A versão corrente diverge da esperada."""


class SemMementoWorkflow(LookupError):
    """Não há atualização anterior disponível para restaurar."""


@dataclass(frozen=True, slots=True)
class MementoWorkflow:
    definicao: "DefinicaoWorkflow" = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.definicao, DefinicaoWorkflow):
            raise WorkflowInvalido("memento de workflow inválido")


def _validar_unicode(texto):
    try:
        texto.encode("utf-8")
    except UnicodeEncodeError:
        raise WorkflowInvalido("texto deve conter apenas escalares Unicode") from None


@dataclass(frozen=True, slots=True)
class DefinicaoTarefa:
    id: str = field(repr=False)
    programa_openqasm: str = field(repr=False)
    shots: int = field(repr=False)
    dependencias: tuple[str, ...] = field(default=(), repr=False)

    def __post_init__(self):
        if isinstance(self.id, str):
            _validar_unicode(self.id)
        if not isinstance(self.id, str) or not self.id.strip():
            raise WorkflowInvalido("identificador de tarefa obrigatório")
        if (
            not isinstance(self.programa_openqasm, str)
            or not self.programa_openqasm.strip()
        ):
            raise WorkflowInvalido("fonte OpenQASM obrigatória")
        _validar_unicode(self.programa_openqasm)
        if type(self.shots) is not int or self.shots <= 0:
            raise WorkflowInvalido("shots deve ser inteiro positivo")
        if not isinstance(self.dependencias, (list, tuple)):
            raise WorkflowInvalido("dependências devem ser uma sequência")
        dependencias = tuple(self.dependencias)
        if any(not isinstance(item, str) or not item.strip() for item in dependencias):
            raise WorkflowInvalido("identificador de dependência inválido")
        for item in dependencias:
            _validar_unicode(item)
        object.__setattr__(self, "dependencias", dependencias)


@dataclass(frozen=True, slots=True)
class DefinicaoWorkflow:
    nome: str = field(repr=False)
    tarefas: tuple[DefinicaoTarefa, ...] = field(repr=False)
    descricao: str | None = field(default=None, repr=False)

    def __post_init__(self):
        if not isinstance(self.nome, str) or not self.nome.strip():
            raise WorkflowInvalido("nome do workflow obrigatório")
        _validar_unicode(self.nome)
        if self.descricao is not None and not isinstance(self.descricao, str):
            raise WorkflowInvalido("descrição deve ser textual")
        if self.descricao is not None:
            _validar_unicode(self.descricao)
        if not isinstance(self.tarefas, (list, tuple)):
            raise WorkflowInvalido("tarefas devem ser uma sequência")
        tarefas = tuple(self.tarefas)
        if not tarefas:
            raise WorkflowInvalido("workflow deve conter tarefas")
        if any(not isinstance(tarefa, DefinicaoTarefa) for tarefa in tarefas):
            raise WorkflowInvalido("tarefa inválida")

        ids = [tarefa.id for tarefa in tarefas]
        if len(ids) != len(set(ids)):
            raise WorkflowInvalido("identificadores de tarefa devem ser únicos")

        ids_conhecidos = set(ids)
        for tarefa in tarefas:
            dependencias = tarefa.dependencias
            if len(dependencias) != len(set(dependencias)):
                raise WorkflowInvalido("dependências devem ser distintas")
            if tarefa.id in dependencias:
                raise WorkflowInvalido(
                    "dependência não pode apontar para a própria tarefa"
                )
            if any(dependencia not in ids_conhecidos for dependencia in dependencias):
                raise WorkflowInvalido("dependência deve identificar tarefa existente")

        grafo = {tarefa.id: tarefa.dependencias for tarefa in tarefas}
        try:
            TopologicalSorter(grafo).prepare()
        except CycleError:
            raise WorkflowInvalido("dependências não podem conter ciclos") from None
        object.__setattr__(self, "tarefas", tarefas)


@dataclass(frozen=True, slots=True)
class Workflow:
    proprietario_id: str
    definicao: DefinicaoWorkflow = field(repr=False)
    id: str | None = None
    versao: int = 1

    def __post_init__(self):
        if (
            not isinstance(self.proprietario_id, str)
            or not self.proprietario_id.strip()
        ):
            raise WorkflowInvalido("proprietário obrigatório")
        _validar_unicode(self.proprietario_id)
        if not isinstance(self.definicao, DefinicaoWorkflow):
            raise WorkflowInvalido("definição de workflow inválida")
        if type(self.versao) is not int or self.versao < 1:
            raise WorkflowInvalido("versão deve ser inteira positiva")
        if self.id is None and self.versao != 1:
            raise WorkflowInvalido("versão exige identificador de workflow")
        if self.id is None:
            object.__setattr__(self, "id", str(uuid4()))
        elif isinstance(self.id, str):
            _validar_unicode(self.id)
            if not self.id.strip():
                raise WorkflowInvalido("identificador de workflow inválido")
        else:
            raise WorkflowInvalido("identificador de workflow inválido")

    def criar_memento(self) -> MementoWorkflow:
        return MementoWorkflow(self.definicao)

    def restaurar(self, memento: MementoWorkflow) -> "Workflow":
        if not isinstance(memento, MementoWorkflow):
            raise WorkflowInvalido("memento de workflow inválido")
        return Workflow(
            self.proprietario_id,
            memento.definicao,
            id=self.id,
            versao=self.versao + 1,
        )


@dataclass(frozen=True, slots=True)
class AlteracaoWorkflow:
    versao_esperada: int
    definicao: DefinicaoWorkflow

    def __post_init__(self):
        if type(self.versao_esperada) is not int or self.versao_esperada < 1:
            raise WorkflowInvalido("versão esperada deve ser inteira positiva")
        if not isinstance(self.definicao, DefinicaoWorkflow):
            raise WorkflowInvalido("definição de workflow inválida")


@dataclass(frozen=True, slots=True)
class ResumoWorkflow:
    id: str
    nome: str
    versao: int
