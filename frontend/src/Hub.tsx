import { useState } from 'react'
import { Check, Copy, ArrowRight, ExternalLink } from 'lucide-react'
import { base } from './api'
import { Top, repo } from './Landing'
const tools = [
  [
    'search_restaurants',
    'Find matching open restaurants in your profile city.',
    { query: 'dosa', max_price: 400 },
  ],
  [
    'get_menu',
    'Read eligible dishes and estimates for one restaurant.',
    { restaurant_id: 'R001', min_spice: 2 },
  ],
  [
    'add_to_cart',
    'Add a dish, set quantity, replace, remove or clear.',
    { dish_id: 'D0001', quantity: 1 },
  ],
  ['view_cart', 'Check the current lines, total and effective limits.', {}],
  ['preview_order', 'Get a five-minute quote and private confirmation ID.', {}],
  [
    'place_order',
    'After explicit approval, submit the quote. Above ₹2,000 ask again before sending both IDs.',
    { confirmation_id: '<private preview ID>', approval: 'yes' },
  ],
  ['track_order', 'Get the status and history of an owned order.', { order_id: '<order UUID>' }],
  ['cancel_order', 'Cancel an eligible order after the user requests it.', { order_id: '<order UUID>' }],
] as const
function Snippet({ code }: { code: string }) {
  const [status, set] = useState('')
  return (
    <div className="snippet">
      <code>{code}</code>
      <button
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(code)
            set('Copied')
          } catch {
            set('Select text to copy')
          }
        }}
      >
        {status === 'Copied' ? <Check /> : <Copy />}
        {status || 'Copy'}
      </button>
    </div>
  )
}
export default function Hub() {
  return (
    <div className="public">
      <Top />
      <main className="developer wrap stack">
        <p className="overline">Developer hub</p>
        <h1>
          Twiggy over <em>MCP</em>
        </h1>
        <p>
          Model Context Protocol lets an AI assistant discover and call typed tools. Connect an
          authenticated client to the same shopping operations Genie uses.
        </p>
        <div className="protocol">
          {[
            'External AI client',
            'Twiggy MCP server',
            'Commerce services',
            'Guardrails',
            'PostgreSQL',
          ].map((name, i) => (
            <span key={name}>
              {i !== 0 && <ArrowRight size={16} />}
              {name}
            </span>
          ))}
        </div>
        <h2>Connect with MCP Inspector</h2>
        <p>
          Choose Streamable HTTP. Enter this endpoint, set the Authorization header privately and
          connect. List tools before calling one.
        </p>
        <Snippet code={base + '/mcp'} />
        <Snippet code={'Authorization: Bearer <your-token>'} />
        <p>
          Use a member access token or a fresh evaluator token from the{' '}
          <a href={repo + '#how-to-obtain-a-test-token'}>token guide</a>. Keep credentials private.
          The independent Python SDK client has been verified against the hosted HTTPS endpoint, and
          MCP Inspector has been verified locally. Commercial assistant compatibility remains
          unverified.
        </p>
        <h2>Eight shopping tools</h2>
        <p>
          Expand a tool for sample JSON arguments. Use <code>tools/list</code> for current schemas.
        </p>
        {tools.map(([name, desc, args]) => (
          <details className="panel" key={name}>
            <summary>{name}</summary>
            <p>{desc}</p>
            <pre>{JSON.stringify(args, null, 2)}</pre>
          </details>
        ))}
        <h2>Structured results</h2>
        <p>
          Example excerpts from the development exercise. Read the full <code>structuredContent</code>{' '}
          and check for errors before reporting success.
        </p>
        <pre>
          {JSON.stringify(
            {
              ok: true,
              cart: { total: 343, items: [{ dish_id: 'D0001', quantity: 1, unit_price: 343 }] },
            },
            null,
            2,
          )}
        </pre>
        <pre>
          {JSON.stringify(
            {
              ok: false,
              error: {
                code: 'ALLERGEN_CONFLICT',
                message: 'Choose a dish without the excluded tags.',
                retryable: false,
              },
            },
            null,
            2,
          )}
        </pre>
        <p>
          Always show the preview and request approval. A second challenge requires another decision.
          Every order is simulated.
        </p>
        <div className="actions">
          {['MCP_CLIENT_SETUP.md', 'MCP_TOOLS.md', 'mcp-tools.json'].map((f) => (
            <a className="link" key={f} href={repo + '/blob/main/docs/' + f}>
              {f} <ExternalLink size={15} />
            </a>
          ))}
        </div>
      </main>
    </div>
  )
}
