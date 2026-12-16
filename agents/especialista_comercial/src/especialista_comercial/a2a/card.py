"""Agent Card do especialista comercial (contracts/agent-card-comercial.json)."""

from __future__ import annotations

from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentProvider, AgentSkill

from agentes_common.a2a_utils import PROTOCOLO_A2A
from agentes_common.especialista_base import ROTA_A2A


def criar_agent_card(url_publica: str, versao: str) -> AgentCard:
    return AgentCard(
        name="Especialista Comercial",
        description=(
            "Agente especialista da TechNova Soluções em TI que atende clientes interessados em "
            "adquirir ou contratar os softwares da empresa: produtos, planos, modalidades de "
            "contratação, demonstrações e contato com vendas."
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
                id="catalogo-de-produtos",
                name="Catálogo de produtos",
                description="Apresenta os softwares da empresa, suas funcionalidades e para qual "
                "perfil de cliente cada um é indicado.",
                tags=["comercial", "produtos", "funcionalidades", "software"],
                examples=[
                    "Quais softwares vocês oferecem para gestão empresarial?",
                    "O ERP de vocês tem módulo financeiro?",
                ],
            ),
            AgentSkill(
                id="planos-e-precos",
                name="Planos, preços e licenciamento",
                description="Explica planos, modalidades de licenciamento (assinatura, "
                "on-premises), faixas de preço de referência e condições comerciais.",
                tags=["comercial", "precos", "planos", "licenca", "assinatura"],
                examples=[
                    "Quanto custa licenciar o software de gestão?",
                    "Quais planos vocês oferecem para o ERP?",
                ],
            ),
            AgentSkill(
                id="contratacao-e-demonstracao",
                name="Contratação e demonstração",
                description="Orienta como contratar, solicitar demonstração, proposta comercial "
                "ou falar com o time de vendas.",
                tags=["comercial", "contratacao", "demonstracao", "proposta", "vendas"],
                examples=[
                    "Como contrato uma demonstração?",
                    "Como solicito uma proposta comercial?",
                ],
            ),
        ],
    )
