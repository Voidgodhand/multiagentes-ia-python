import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../src/App';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

beforeEach(() => {
  localStorage.clear();
});

describe('chat de atendimento', () => {
  it('salva o nome e habilita o campo de pergunta', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.type(screen.getByLabelText('Seu nome'), 'Ana');
    await user.click(screen.getByRole('button', { name: /Come/ }));

    expect(await screen.findByRole('heading', { name: /Ana/ })).toBeInTheDocument();
    expect(localStorage.getItem('technova.chat.nomeUsuario')).toBe('Ana');
    expect(screen.getByLabelText('Sua pergunta')).toBeEnabled();
  });

  it('envia a pergunta ao orquestrador e mostra a resposta', async () => {
    const user = userEvent.setup();
    const answer = {
      id_atendimento: 'atendimento-1',
      nome_usuario: 'Ana',
      pergunta: 'Como abro um chamado de suporte?',
      categorias: ['suporte_geral'],
      agentes_responsaveis: [{ id: 'orquestrador', nome: 'Orquestrador', tipo: 'orquestrador' }],
      resposta: 'Abra um chamado pelo portal de suporte.',
      proximos_passos: [],
      status: 'sucesso',
      avisos: [],
      correlation_id: 'correlation-1',
      criado_em: '2026-12-16T00:00:00Z',
      duracao_ms: 10,
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/health')) {
        return {
          ok: true,
          json: async () => ({ status: 'ok', dependencias: {} }),
        } as Response;
      }
      return { ok: true, json: async () => answer } as Response;
    });
    vi.stubGlobal('fetch', fetchMock);
    localStorage.setItem('technova.chat.nomeUsuario', 'Ana');

    render(<App />);
    await user.type(screen.getByLabelText('Sua pergunta'), answer.pergunta);
    await user.click(screen.getByRole('button', { name: 'Enviar pergunta' }));

    expect(await screen.findByText(answer.resposta)).toBeInTheDocument();
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/orquestrador/api/v1/atendimentos',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ nome_usuario: 'Ana', pergunta: answer.pergunta }),
        }),
      );
    });
  });
});
