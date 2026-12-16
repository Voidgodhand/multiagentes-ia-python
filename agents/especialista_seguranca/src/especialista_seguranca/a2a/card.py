"""Agent Card do especialista de segurança (contracts/agent-card-seguranca.json)."""

from __future__ import annotations

from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentProvider, AgentSkill

from agentes_common.a2a_utils import PROTOCOLO_A2A
from agentes_common.especialista_base import ROTA_A2A


def criar_agent_card(url_publica: str, versao: str) -> AgentCard:
    return AgentCard(
        name="Especialista em Segurança da Informação",
        description=(
            "Agente especialista da TechNova Soluções em TI que responde perguntas sobre "
            "segurança da informação dos sistemas da empresa: proteção de dados, autenticação, "
            "boas práticas, incidentes e conformidade. Recusa solicitações de natureza ofensiva."
        ),
        version=versao,
        provider=AgentProvider(
            organization="TechNova Soluções em TI", url="https://technova.example"
        ),
        supported_interfaces=[
            AgentInterface(
                url=url_publica.rstrip("/") + ROTA_A2A,
                protocol_binding="JSONRPC",
                protocol_version=PROTOCOLO_A2A,
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain", "application/json"],
        skills=[
            AgentSkill(
                id="protecao-de-dados",
                name="Proteção de dados e privacidade",
                description="Explica como os sistemas protegem dados (criptografia, "
                "armazenamento de senhas, backups) e aspectos de privacidade e LGPD.",
                tags=["seguranca", "criptografia", "lgpd", "privacidade", "dados"],
                examples=[
                    "Os dados do sistema são criptografados?",
                    "Como vocês protegem as senhas dos usuários?",
                    "O sistema está adequado à LGPD?",
                ],
            ),
            AgentSkill(
                id="autenticacao-e-acesso",
                name="Autenticação e controle de acesso",
                description="Orienta sobre autenticação em dois fatores, políticas de senha, "
                "perfis de acesso e boas práticas de conta.",
                tags=["seguranca", "autenticacao", "2fa", "mfa", "acesso"],
                examples=[
                    "Como ativo a autenticação em dois fatores?",
                    "Qual a política de senhas do portal?",
                ],
            ),
            AgentSkill(
                id="incidentes-e-ameacas",
                name="Incidentes e ameaças",
                description="Orienta de forma defensiva sobre phishing, e-mails suspeitos, "
                "vulnerabilidades e como reportar incidentes de segurança.",
                tags=["seguranca", "phishing", "incidente", "vulnerabilidade"],
                examples=[
                    "Recebi um e-mail suspeito em nome da empresa, o que faço?",
                    "Como reporto uma vulnerabilidade encontrada no sistema?",
                ],
            ),
        ],
    )
