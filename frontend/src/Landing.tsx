import { useState } from 'react'
import {
  ArrowRight,
  MessageCircle,
  SlidersHorizontal,
  ShieldCheck,
  Sparkles,
  Menu,
  X,
  Plug,
  ArrowUpRight,
  Play,
  Leaf,
  Wallet,
  ShoppingBag,
  Route,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Brand } from './ui'
import { member } from './api'
export const repo = 'https://github.com/anushka326/twiggy-genie'
export function Top() {
  const [open, setOpen] = useState(false)
  return (
    <header className="site-nav wrap row">
      <Brand />
      <nav className={open ? 'open' : ''} onClick={() => setOpen(false)}>
        <Link to="/discover">Discover</Link>
        <a href="/#how">How it works</a>
        <Link to="/mcp">MCP integration</Link>
      </nav>
      <div className="flex items-center gap-5">
        {!member() && (
          <Link className="login" to="/login">
            Log in
          </Link>
        )}
        <Link className="btn" to={member() ? '/chat' : '/signup'}>
          {member() ? 'Open Genie' : 'Get started'}
          <ArrowRight size={17} />
        </Link>
        <button
          className="mobile-nav icon"
          aria-label="Navigation"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  )
}
export default function Landing() {
  return (
    <div className="public">
      <Top />
      <main>
        <section className="hero wrap">
          <div className="pitch">
            <span className="eyebrow">
              <Sparkles size={15} /> AI food ordering assistant
            </span>
            <h1>
              Your cravings.
              <br />
              Your rules.
              <br />
              <em>One conversation.</em>
            </h1>
            <p>
              Discover food, customise your cart and order in plain English. Genie keeps your diet,
              allergies and budget in mind.
            </p>
            <div className="actions">
              <Link className="btn" to={member() ? '/chat' : '/signup'}>
                Start ordering <ArrowRight size={19} />
              </Link>
              <a className="explore" href="#how">
                <span>
                  <Play fill="currentColor" size={13} />
                </span>{' '}
                Explore how it works
              </a>
            </div>
          </div>
          <div className="hero-art">
            <img
              src="/food/feast.webp"
              alt="A bowl of fragrant paneer biryani with mint and lime"
              fetchPriority="high"
            />
            <svg viewBox="0 0 66 68" aria-hidden="true" className="rays">
              <path
                d="M10 42l25 5M19 9l25 22M54 3l1 16"
                stroke="currentColor"
                strokeWidth="6"
                strokeLinecap="round"
              />
            </svg>
            <div className="example">
              <div className="request">Something spicy under ₹400, please!</div>
              <div className="reply">
                <img src="/genie.svg" alt="" />
                <div>
                  <strong>
                    Genie <small>Example</small>
                  </strong>
                  <p>How about biryani? I’ll check your preferences.</p>
                </div>
              </div>
            </div>
          </div>
        </section>
        <section className="how section" id="how">
          <div className="wrap">
            <p className="overline">How it works</p>
            <h2>From craving to cart</h2>
            <div className="steps">
              {[
                [
                  MessageCircle,
                  'Tell Genie what you want',
                  'Ask for a dish, set a budget or mention what to avoid.',
                ],
                [
                  SlidersHorizontal,
                  'Find your match',
                  'Compare dishes, then change portions or swap items in chat.',
                ],
                [ShieldCheck, 'Review and confirm', 'Check your cart and approve your simulated order.'],
              ].map(([Icon, title, text], i) => (
                <article key={i}>
                  <div className="row">
                    <span className="tile">
                      <Icon />
                    </span>
                    <span className="number">0{i + 1}</span>
                  </div>
                  <h3>{String(title)}</h3>
                  <p>{String(text)}</p>
                </article>
              ))}
            </div>
            <div className="features">
              {[
                [Leaf, 'Diet & allergen filters'],
                [Wallet, 'Budget checks'],
                [ShoppingBag, 'Cart edits in chat'],
                [Route, 'Live order tracking'],
              ].map(([Icon, label], i) => (
                <div key={i}>
                  <Icon />
                  {String(label)}
                </div>
              ))}
            </div>
          </div>
        </section>
        <section className="wrap hub-teaser">
          <div>
            <p className="overline">
              <Plug size={16} /> Developer hub
            </p>
            <h2>Bring your own assistant</h2>
            <p>Connect an external AI client to Twiggy’s authenticated MCP server.</p>
          </div>
          <Link className="btn" to="/mcp">
            Explore MCP <ArrowUpRight />
          </Link>
        </section>
      </main>
      <footer className="wrap row">
        <Brand />
        <span>AI Open 2026 · Simulated orders only. No payments or deliveries.</span>
        <a href={repo}>GitHub</a>
        <Link to="/mcp">MCP docs</Link>
      </footer>
    </div>
  )
}
