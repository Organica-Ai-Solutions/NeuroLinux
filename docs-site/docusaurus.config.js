// @ts-check
// Docusaurus configuration for NeuroLinux documentation

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'NeuroLinux',
  tagline: 'Agentic AI Operating Layer for Edge Systems',
  favicon: 'img/favicon.ico',

  url: 'https://docs.neurolinux.ai',
  baseUrl: '/',

  organizationName: 'Organica-Ai-Solutions',
  projectName: 'NeuroLinux',

  onBrokenLinks: 'throw',
  onBrokenMarkdownLinks: 'warn',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: './sidebars.js',
          editUrl: 'https://github.com/Organica-Ai-Solutions/NeuroLinux/tree/main/docs-site/',
        },
        blog: {
          showReadingTime: true,
          editUrl: 'https://github.com/Organica-Ai-Solutions/NeuroLinux/tree/main/docs-site/',
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      image: 'img/neurolinux-social-card.png',
      navbar: {
        title: 'NeuroLinux',
        logo: {
          alt: 'NeuroLinux Logo',
          src: 'img/logo.svg',
        },
        items: [
          {
            type: 'docSidebar',
            sidebarId: 'tutorialSidebar',
            position: 'left',
            label: 'Documentation',
          },
          {
            to: '/docs/api/integration',
            label: 'API Reference',
            position: 'left',
          },
          {
            to: '/blog',
            label: 'Blog',
            position: 'left',
          },
          {
            href: 'https://github.com/Organica-Ai-Solutions/NeuroLinux',
            label: 'GitHub',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Documentation',
            items: [
              { label: 'Getting Started', to: '/docs/intro' },
              { label: 'Installation', to: '/docs/installation' },
              { label: 'API Reference', to: '/docs/api/integration' },
            ],
          },
          {
            title: 'Community',
            items: [
              { label: 'GitHub Discussions', href: 'https://github.com/Organica-Ai-Solutions/NeuroLinux/discussions' },
              { label: 'Discord', href: 'https://discord.gg/neurolinux' },
              { label: 'Twitter', href: 'https://twitter.com/neurolinux' },
            ],
          },
          {
            title: 'More',
            items: [
              { label: 'Blog', to: '/blog' },
              { label: 'GitHub', href: 'https://github.com/Organica-Ai-Solutions/NeuroLinux' },
              { label: 'NIS Protocol', href: 'https://github.com/Organica-Ai-Solutions/NIS_Protocol' },
            ],
          },
        ],
        copyright: `Copyright © ${new Date().getFullYear()} Organica AI Solutions. Built with Docusaurus.`,
      },
      prism: {
        theme: require('prism-react-renderer').themes.github,
        darkTheme: require('prism-react-renderer').themes.dracula,
        additionalLanguages: ['bash', 'python', 'json', 'yaml'],
      },
      algolia: {
        appId: 'YOUR_APP_ID',
        apiKey: 'YOUR_SEARCH_API_KEY',
        indexName: 'neurolinux',
        contextualSearch: true,
      },
    }),
};

module.exports = config;
