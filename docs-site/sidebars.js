/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  tutorialSidebar: [
    'intro',
    {
      type: 'category',
      label: 'Getting Started',
      items: [
        'getting-started/installation',
        'getting-started/quickstart',
        'getting-started/raspberry-pi',
        'getting-started/docker',
      ],
    },
    {
      type: 'category',
      label: 'Core Concepts',
      items: [
        'concepts/architecture',
        'concepts/agents',
        'concepts/cognitive-service',
        'concepts/key-management',
      ],
    },
    {
      type: 'category',
      label: 'API Reference',
      items: [
        'api/integration',
        'api/cognitive',
        'api/keys',
        'api/authentication',
      ],
    },
    {
      type: 'category',
      label: 'CLI Reference',
      items: [
        'cli/neuroctl',
        'cli/commands',
      ],
    },
    {
      type: 'category',
      label: 'Deployment',
      items: [
        'deployment/raspberry-pi',
        'deployment/docker',
        'deployment/kubernetes',
        'deployment/profiles',
      ],
    },
    {
      type: 'category',
      label: 'Advanced',
      items: [
        'advanced/custom-agents',
        'advanced/plugins',
        'advanced/security',
        'advanced/monitoring',
      ],
    },
  ],
};

module.exports = sidebars;
