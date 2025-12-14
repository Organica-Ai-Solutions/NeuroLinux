import React from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import styles from './index.module.css';

const FeatureList = [
  {
    title: '🧠 Cognitive AI',
    description: (
      <>
        9 advanced AI capabilities including consciousness evaluation, 
        physics simulation, autonomous execution, and safety alignment.
      </>
    ),
  },
  {
    title: '🔐 Hybrid Key Management',
    description: (
      <>
        Use your own API keys (encrypted locally) or Organica's pooled keys.
        Automatic fallback to local models when offline.
      </>
    ),
  },
  {
    title: '🚀 Edge-First Design',
    description: (
      <>
        Runs on 2GB Raspberry Pi with local LLMs (BitNet, llama.cpp).
        No cloud required for basic operation.
      </>
    ),
  },
  {
    title: '💬 Natural Language Control',
    description: (
      <>
        Talk to your system: "restart the vision service" or "show CPU usage".
        AI understands intent and executes safely.
      </>
    ),
  },
  {
    title: '🤖 Multi-Agent Runtime',
    description: (
      <>
        5+ specialized agents for vision, voice, CAN bus, robotics, and more.
        Each agent has bounded domains and reports upward.
      </>
    ),
  },
  {
    title: '📦 Deployment Profiles',
    description: (
      <>
        Pre-configured for drones, automotive, smart cities, and droids.
        Deploy to any Linux edge device.
      </>
    ),
  },
];

function Feature({title, description}) {
  return (
    <div className={clsx('col col--4')}>
      <div className="padding-horiz--md padding-vert--lg">
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
    </div>
  );
}

function HomepageHeader() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <header className={clsx('hero hero--primary', styles.heroBanner)}>
      <div className="container">
        <h1 className="hero__title">{siteConfig.title}</h1>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <div className={styles.buttons}>
          <Link
            className="button button--secondary button--lg"
            to="/docs/intro">
            Get Started →
          </Link>
          <Link
            className="button button--outline button--lg margin-left--md"
            to="https://github.com/Organica-Ai-Solutions/NeuroLinux">
            GitHub
          </Link>
        </div>
        <div className={styles.badges}>
          <img src="https://img.shields.io/badge/version-0.5.3-blue" alt="Version" />
          <img src="https://img.shields.io/badge/NIS%20Protocol-v4.1-green" alt="NIS Protocol" />
          <img src="https://img.shields.io/badge/platform-Raspberry%20Pi%205-red" alt="Platform" />
        </div>
      </div>
    </header>
  );
}

function CodeExample() {
  return (
    <div className={styles.codeSection}>
      <div className="container">
        <div className="row">
          <div className="col col--6">
            <h2>Simple CLI</h2>
            <pre className={styles.codeBlock}>
{`# Chat with any LLM
neuroctl chat "Hello, how are you?"

# Use cognitive processing
neuroctl chat "Should I proceed?" --cognitive

# Manage API keys
neuroctl keys add openai sk-xxx
neuroctl keys list

# Check system status
neuroctl status`}
            </pre>
          </div>
          <div className="col col--6">
            <h2>REST API</h2>
            <pre className={styles.codeBlock}>
{`# Chat endpoint
POST /chat
{
  "message": "Hello!",
  "provider": "openai",
  "use_cognitive": true
}

# Response
{
  "response": "Hello! How can I help?",
  "provider": "openai",
  "model": "gpt-4o-mini",
  "tokens_used": 25,
  "cognitive_analysis": {
    "safety_level": "safe"
  }
}`}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}

function SubscriptionTiers() {
  return (
    <div className={styles.tiersSection}>
      <div className="container">
        <h2 className="text--center margin-bottom--lg">Subscription Tiers</h2>
        <div className="row">
          <div className="col col--4">
            <div className={styles.tierCard}>
              <h3>Free</h3>
              <div className={styles.price}>$0</div>
              <ul>
                <li>✓ Bring your own API keys</li>
                <li>✓ Local models (BitNet, llama.cpp)</li>
                <li>✓ All cognitive capabilities</li>
                <li>✓ Community support</li>
              </ul>
            </div>
          </div>
          <div className="col col--4">
            <div className={clsx(styles.tierCard, styles.tierCardFeatured)}>
              <h3>Pro</h3>
              <div className={styles.price}>$9.99/mo</div>
              <ul>
                <li>✓ Everything in Free</li>
                <li>✓ 100K tokens/month pooled access</li>
                <li>✓ All cloud providers</li>
                <li>✓ Email support</li>
              </ul>
            </div>
          </div>
          <div className="col col--4">
            <div className={styles.tierCard}>
              <h3>Enterprise</h3>
              <div className={styles.price}>Custom</div>
              <ul>
                <li>✓ Everything in Pro</li>
                <li>✓ Unlimited tokens</li>
                <li>✓ Dedicated API keys</li>
                <li>✓ SLA guarantee</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title={`${siteConfig.title} - Agentic AI for Edge Systems`}
      description="NeuroLinux is an agentic AI operating layer for Linux-based edge systems. Natural language control, cognitive AI, and hybrid key management.">
      <HomepageHeader />
      <main>
        <section className={styles.features}>
          <div className="container">
            <div className="row">
              {FeatureList.map((props, idx) => (
                <Feature key={idx} {...props} />
              ))}
            </div>
          </div>
        </section>
        <CodeExample />
        <SubscriptionTiers />
      </main>
    </Layout>
  );
}
