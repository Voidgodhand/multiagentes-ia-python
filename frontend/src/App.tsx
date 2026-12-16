import { useEffect, useRef, useState } from 'react';
import type { FormEvent, KeyboardEvent } from 'react';
import './app.css';

type ApiAnswer = {
  id_atendimento: string;
  resposta: string;
  agentes_responsaveis: { id: string; nome: string; tipo: string }[];
  proximos_passos: string[];
  status: 'sucesso' | 'parcial' | 'erro';
  avisos: string[];
  categorias: string[];
  correlation_id: string;
  duracao_ms: number;
  criado_em: string;
};
type Message = { id: string; question: string; answer?: ApiAnswer; error?: string; code?: string };
const URL = '/orquestrador/api/v1/atendimentos';
const categories: Record<string, string> = {
  suporte_geral: 'Suporte e dúvidas gerais',
  seguranca: 'Segurança da informação',
  comercial: 'Comercial',
  fora_de_escopo: 'Fora do escopo',
};
const names: Record<string, string> = {
  orquestrador: 'Orquestrador',
  especialista_seguranca: 'Segurança',
  especialista_comercial: 'Comercial',
};
function uuid() {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
}

export default function App() {
  const [name, setName] = useState(() => {
    try {
      return localStorage.getItem('technova.chat.nomeUsuario') || '';
    } catch {
      return '';
    }
  });
  const [editing, setEditing] = useState(!name),
    [nameDraft, setNameDraft] = useState(name),
    [messages, setMessages] = useState<Message[]>([]),
    [question, setQuestion] = useState(''),
    [busy, setBusy] = useState(false),
    [health, setHealth] = useState<'verificando' | 'disponivel' | 'limitado' | 'indisponivel'>(
      'verificando',
    ),
    [offline, setOffline] = useState<string[]>([]),
    [details, setDetails] = useState<string | null>(null),
    [copied, setCopied] = useState('');
  const bottom = useRef<HTMLDivElement>(null),
    input = useRef<HTMLTextAreaElement>(null),
    controller = useRef<AbortController | null>(null);
  async function checkHealth() {
    try {
      const r = await fetch('/orquestrador/health', { signal: AbortSignal.timeout(5000) });
      if (!r.ok) throw Error();
      const d = await r.json();
      const down = Object.entries(d.dependencias || {})
        .filter(([, v]) => v === 'indisponivel')
        .map(([k]) => k);
      setOffline(down);
      setHealth(d.status === 'degradado' ? 'limitado' : 'disponivel');
    } catch {
      setHealth('indisponivel');
    }
  }
  useEffect(() => {
    const initial = setTimeout(() => void checkHealth(), 0);
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') void checkHealth();
    }, 30000);
    return () => {
      clearTimeout(initial);
      clearInterval(timer);
      controller.current?.abort();
    };
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView({
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    });
  }, [messages, busy]);
  function saveName(e: FormEvent) {
    e.preventDefault();
    const n = nameDraft.trim();
    if (!n || n.length > 100) return;
    setName(n);
    try {
      localStorage.setItem('technova.chat.nomeUsuario', n);
    } catch {
      /* Armazenamento pode estar desabilitado pelo navegador. */
    }
    setEditing(false);
    input.current?.focus();
  }
  async function send(text = question) {
    const q = text.trim();
    if (!name || !q || q.length > 2000 || busy) return;
    const id = uuid(),
      correlation = uuid();
    setMessages((m) => [...m, { id, question: q }]);
    setQuestion('');
    setBusy(true);
    controller.current = new AbortController();
    try {
      const response = await fetch(URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
          'X-Correlation-ID': correlation,
        },
        body: JSON.stringify({ nome_usuario: name, pergunta: q }),
        signal: AbortSignal.any([controller.current.signal, AbortSignal.timeout(60000)]),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        const field = body?.erro?.detalhes?.[0];
        const err =
          response.status === 422
            ? `Não foi possível enviar: ${field?.campo === 'nome_usuario' ? 'o nome' : 'a pergunta'} ${field?.problema || 'é inválida'}.`
            : response.status === 413
              ? 'A pergunta é grande demais. Reduza o texto e tente de novo.'
              : response.status === 502 || response.status === 503 || response.status === 504
                ? 'O atendimento está indisponível no momento. Tente novamente em instantes.'
                : 'Ocorreu um erro inesperado no atendimento.';
        setMessages((m) =>
          m.map((x) =>
            x.id === id ? { ...x, error: err, code: body?.erro?.correlation_id || correlation } : x,
          ),
        );
        return;
      }
      if (!body || !Array.isArray(body.agentes_responsaveis) || typeof body.resposta !== 'string')
        throw Error();
      setMessages((m) => m.map((x) => (x.id === id ? { ...x, answer: body } : x)));
      void checkHealth();
    } catch (e) {
      if ((e as Error).name === 'AbortError') return;
      const err =
        (e as Error).name === 'TimeoutError'
          ? 'O atendimento demorou mais que o esperado.'
          : 'Não foi possível conectar ao atendimento. Verifique sua conexão.';
      setMessages((m) => m.map((x) => (x.id === id ? { ...x, error: err, code: correlation } : x)));
    } finally {
      setBusy(false);
      controller.current = null;
      input.current?.focus();
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    void send();
  }
  function enter(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void send();
    }
  }
  const availability =
    health === 'disponivel'
      ? 'Disponível'
      : health === 'limitado'
        ? `Limitado: ${offline.map((x) => (x.includes('comercial') ? 'Comercial' : x.includes('seguranca') ? 'Segurança' : x)).join(', ') || 'especialista'} fora do ar`
        : health === 'indisponivel'
          ? 'Indisponível'
          : 'Verificando…';
  return (
    <main className="shell">
      <header>
        <div className="brand">
          <div className="logo" aria-hidden="true">
            ✦
          </div>
          <div>
            <h1>
              TechNova <span>· Atendimento</span>
            </h1>
            <p>Estamos aqui para ajudar você</p>
          </div>
        </div>
        <div className="tools">
          <span className={`health ${health}`} role="status">
            <i /> {availability}
          </span>
          {name && (
            <>
              <button
                className="quiet"
                onClick={() => {
                  setNameDraft(name);
                  setEditing(true);
                }}
              >
                Alterar nome
              </button>
              <button
                className="quiet"
                onClick={() => {
                  if (confirm('Iniciar nova conversa? O histórico será apagado.')) {
                    controller.current?.abort();
                    setBusy(false);
                    setMessages([]);
                  }
                }}
              >
                Nova conversa
              </button>
            </>
          )}
        </div>
      </header>
      <section className="conversation" role="log" aria-live="polite" aria-label="Conversa">
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-icon">✧</div>
            <h2>{name ? `Olá, ${name}!` : 'Bem-vindo ao atendimento'}</h2>
            <p>Pergunte sobre suporte, segurança da informação ou nossos produtos e planos.</p>
            <div className="suggestions">
              {[
                'Como abro um chamado de suporte?',
                'Como vocês protegem as senhas?',
                'Quais são os planos disponíveis?',
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => {
                    if (!name) {
                      setEditing(true);
                      setNameDraft('');
                    } else {
                      void send(q);
                    }
                  }}
                >
                  {q}
                  <span>↗</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => (
            <article className="turn" key={m.id}>
              <div className="user-row">
                <div className="user-bubble">
                  <small>
                    {name}{' '}
                    <time>
                      {new Date().toLocaleTimeString('pt-BR', {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </time>
                  </small>
                  <p>{m.question}</p>
                </div>
              </div>
              {m.answer ? (
                <div className={`answer ${m.answer.status}`}>
                  <div className="agent-list">
                    {m.answer.agentes_responsaveis.map((a, i) => (
                      <span className={`agent agent-${a.tipo}`} key={`${a.id}${i}`}>
                        <b>
                          {a.tipo === 'especialista_seguranca'
                            ? '⬡'
                            : a.tipo === 'especialista_comercial'
                              ? '▣'
                              : '✦'}
                        </b>
                        {names[a.tipo] || 'Agente'} · {a.nome}
                      </span>
                    ))}
                  </div>
                  {m.answer.status !== 'sucesso' && (
                    <strong className="status-label">
                      {m.answer.status === 'parcial'
                        ? '⚠ Resposta parcial'
                        : '! Não foi possível atender completamente'}
                    </strong>
                  )}
                  <p className="answer-text">{m.answer.resposta}</p>
                  {m.answer.avisos?.length > 0 && (
                    <aside>
                      {m.answer.avisos.map((w, i) => (
                        <p key={i}>⚠ {w}</p>
                      ))}
                    </aside>
                  )}
                  {m.answer.proximos_passos?.length > 0 && (
                    <div className="next">
                      <strong>Próximos passos</strong>
                      <ul>
                        {m.answer.proximos_passos.map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <footer>
                    <time>
                      {new Date(m.answer.criado_em).toLocaleTimeString('pt-BR', {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </time>
                    <button
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(m.answer?.resposta || '');
                          setCopied(m.id);
                          setTimeout(() => setCopied(''), 2000);
                        } catch {
                          setCopied('falha');
                        }
                      }}
                    >
                      {copied === m.id
                        ? 'Resposta copiada'
                        : copied === 'falha'
                          ? 'Não foi possível copiar'
                          : 'Copiar resposta'}
                    </button>
                    <button onClick={() => setDetails(details === m.id ? null : m.id)}>
                      {details === m.id ? 'Fechar detalhes' : 'Detalhes'}
                    </button>
                  </footer>
                  {details === m.id && (
                    <div className="details">
                      <b>Detalhes do atendimento</b>
                      <p>
                        Categoria: {m.answer.categorias.map((c) => categories[c] || c).join(', ')}
                      </p>
                      <p>Código do atendimento: {m.answer.correlation_id}</p>
                      <p>
                        Tempo de resposta:{' '}
                        {(m.answer.duracao_ms / 1000).toLocaleString('pt-BR', {
                          minimumFractionDigits: 1,
                          maximumFractionDigits: 1,
                        })}{' '}
                        s
                      </p>
                    </div>
                  )}
                </div>
              ) : m.error ? (
                <div className="failure">
                  <p>{m.error}</p>
                  <small>Código do atendimento: {m.code}</small>
                  {!m.error.includes('pergunta é grande') &&
                    !m.error.includes('Não foi possível enviar') && (
                      <button onClick={() => void send(m.question)}>Tentar novamente</button>
                    )}
                </div>
              ) : null}
            </article>
          ))
        )}
        {busy && (
          <div role="status" className="thinking">
            <span className="dots">•••</span> Atendimento respondendo…
          </div>
        )}
        <div ref={bottom} />
      </section>
      <form className="composer" onSubmit={submit}>
        <label className="sr-only" htmlFor="question">
          Sua pergunta
        </label>
        <textarea
          id="question"
          ref={input}
          value={question}
          disabled={!name}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={enter}
          placeholder={name ? 'Digite sua pergunta…' : 'Informe seu nome para começar'}
          rows={2}
          maxLength={2200}
        />
        <div className="compose-bottom">
          <span className={question.length > 2000 ? 'over' : ''}>
            {question.length} de 2000 caracteres
            {question.length > 2000 && ' · Limite de 2000 caracteres atingido.'}
          </span>
          <button
            className="send"
            disabled={!name || !question.trim() || question.length > 2000 || busy}
            aria-label="Enviar pergunta"
          >
            Enviar <span>↑</span>
          </button>
        </div>
        <small>Enter para enviar · Shift + Enter para nova linha</small>
      </form>
      {editing && (
        <div className="overlay">
          <form className="dialog" onSubmit={saveName} aria-labelledby="dialog-title">
            <div className="logo large">✦</div>
            <h2 id="dialog-title">Como podemos te chamar?</h2>
            <p>Seu nome ajuda a personalizar o atendimento.</p>
            <label htmlFor="name">Seu nome</label>
            <input
              id="name"
              value={nameDraft}
              maxLength={120}
              onChange={(e) => setNameDraft(e.target.value)}
              placeholder="Digite seu nome"
            />
            <div className="name-count">{nameDraft.trim().length} de 100 caracteres</div>
            {(!nameDraft.trim() || nameDraft.trim().length > 100) && (
              <small className="validation">Informe um nome de 1 a 100 caracteres.</small>
            )}
            <button
              className="send start"
              disabled={!nameDraft.trim() || nameDraft.trim().length > 100}
            >
              {name ? 'Salvar' : 'Começar'} <span>→</span>
            </button>
            {name && (
              <button type="button" className="quiet cancel" onClick={() => setEditing(false)}>
                Cancelar
              </button>
            )}
          </form>
        </div>
      )}
    </main>
  );
}
