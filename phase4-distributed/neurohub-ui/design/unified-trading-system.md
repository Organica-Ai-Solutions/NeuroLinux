# Unified Trading System UI Design

## Overview
A comprehensive dashboard for monitoring and controlling Organica AI's unified trading system, which coordinates three independent trading platforms:
1. **AlphaCortex** - AI-driven stock trading
2. **ArbitrageMachine** - Cryptocurrency arbitrage
3. **SmartPortfolio** - Market regime analysis

## Design Principles

### 1. Information Hierarchy
- **Primary**: System health and connectivity status
- **Secondary**: Portfolio value and performance metrics
- **Tertiary**: Detailed opportunity data and logs

### 2. Real-time Updates
- 30-second polling intervals (matching orchestrator cache)
- SSE/WebSocket for live price updates
- Visual indicators for data freshness

### 3. Risk Awareness
- Clear paper trading indicators
- Warning banners for experimental systems
- Color-coded status indicators

### 4. Mobile Responsiveness
- Tablet-friendly for demo environments
- Collapsible panels for smaller screens
- Touch-friendly controls

## Component Specifications

### 1. System Status Cards
**Purpose**: Show health and basic metrics for each trading system

**AlphaCortex Card:**
- Color: Blue theme (`border-blue-500/30`)
- Icon: `Cpu` (CPU chip)
- Metrics:
  - Online/Offline status
  - Trading mode (Paper/Live)
  - Equity value
  - Active positions
  - Scheduler status

**ArbitrageMachine Card:**
- Color: Purple theme (`border-purple-500/30`)
- Icon: `Zap` (lightning bolt)
- Metrics:
  - AI status (RUNNING/STOPPED)
  - Total profit
  - Active opportunities
  - Active symbols count

**SmartPortfolio Card:**
- Color: Amber theme (`border-amber-500/30`)
- Icon: `BarChart3` (bar chart)
- Metrics:
  - Market regime (Bullish/Bearish/Neutral)
  - Regime score (0-100)
  - Progress bar visualization

### 2. Consolidated Portfolio Component
**Purpose**: Show total value across all systems

**Design:**
- Large total value display with daily change
- Breakdown by system (Alpaca, Crypto, Arbitrage)
- Progress bars for allocation visualization
- Color-coded change indicators (green/red)

### 3. Arbitrage Opportunities Table
**Purpose**: Display live arbitrage opportunities

**Columns:**
- Symbol (with colored badge)
- Exchange pair (A → B)
- Spread percentage (color-coded)
- Estimated profit
- Action buttons

### 4. System Architecture Panel
**Purpose**: Explain coordination between systems

**Sections:**
- Orchestrator function (30s cache, read-only)
- Conflict resolution (ARB guard)
- Data flow diagram
- Resilience notes

## Color Tokens (Tailwind v4)

```css
/* Trading System Colors */
--color-trading-alpha: 59 130 246;      /* Blue-500 */
--color-trading-arb: 168 85 247;        /* Purple-500 */
--color-trading-portfolio: 245 158 11;  /* Amber-500 */

/* Status Colors */
--color-status-online: 34 197 94;       /* Green-500 */
--color-status-offline: 239 68 68;      /* Red-500 */
--color-status-warning: 245 158 11;     /* Amber-500 */

/* Market Regime Colors */
--color-regime-bullish: 34 197 94;      /* Green-500 */
--color-regime-bearish: 239 68 68;      /* Red-500 */
--color-regime-neutral: 234 179 8;      /* Yellow-500 */
```

## Layout Structure

### Desktop (≥ 1024px)
```
┌─────────────────────────────────────────────────────┐
│ Header: Title + Status + Refresh Button             │
├─────────────────────────────────────────────────────┤
│ ╔═════════╗ ╔═════════╗ ╔═════════╗                │
│ ║ Alpha   ║ ║ Arbitr. ║ ║ Smart   ║                │
│ ║ Cortex  ║ ║ Machine ║ ║ Portf.  ║                │
│ ╚═════════╝ ╚═════════╝ ╚═════════╝                │
├─────────────────────────────────────────────────────┤
│ Consolidated Portfolio ($Total + Daily Change)      │
│ [Progress Bars: Alpaca | Crypto | Arbitrage]       │
├─────────────────────────────────────────────────────┤
│ Arbitrage Opportunities (Table)                     │
│ Symbol | Exchange Pair | Spread | Profit | Actions  │
├─────────────────────────────────────────────────────┤
│ System Architecture Explanation                     │
└─────────────────────────────────────────────────────┘
```

### Tablet (768px - 1023px)
```
┌─────────────────────────────────────┐
│ Header (stacked)                    │
├─────────────────────────────────────┤
│ System Cards (2-col grid)           │
│ [Alpha] [Arbitrage]                 │
│ [SmartPortfolio] [Empty]            │
├─────────────────────────────────────┤
│ Portfolio (full width)              │
├─────────────────────────────────────┤
│ Opportunities (collapsible)         │
├─────────────────────────────────────┤
│ Architecture (collapsible)          │
└─────────────────────────────────────┘
```

### Mobile (< 768px)
```
┌─────────────────────┐
│ Header              │
├─────────────────────┤
│ System Cards (stack)│
│ [Alpha]             │
│ [Arbitrage]         │
│ [SmartPortfolio]    │
├─────────────────────┤
│ Portfolio           │
├─────────────────────┤
│ [Opportunities ▽]   │
├─────────────────────┤
│ [Architecture ▽]    │
└─────────────────────┘
```

## API Integration

### Endpoints
```typescript
// AlphaCortex Unified Endpoints
GET /unified/status      // System health
GET /unified/portfolio   // Total portfolio
GET /unified/regime      // Market regime
GET /unified/arb         // Arbitrage opportunities

// Fallback Data Structure
interface UnifiedTradingData {
  status: {
    alphaCortex: { online, mode, equity, cash, positions, scheduler }
    arbitrageMachine: { online, aiStatus, profit, opportunities }
    smartPortfolio: { online, marketRegime, regimeScore }
    lastUpdated: string
  }
  portfolio: {
    totalValue: number
    breakdown: { alpaca, crypto, arbitrage }
    dailyChange: number
    dailyChangePercent: number
  }
  arbitrage: {
    activeSymbols: string[]
    opportunities: Array<{
      symbol: string
      exchangeA: string
      exchangeB: string
      spreadPercent: number
      estimatedProfit: number
    }>
  }
}
```

### Error Handling
1. **Connection Failed**: Show error banner with retry button
2. **Partial Data**: Display available data with warnings
3. **Timeout**: Use cached data with "stale" indicator
4. **Fallback**: Use default data structure with offline indicators

## Interaction Patterns

### 1. Refresh Flow
```
User clicks Refresh → Show spinner → Fetch all endpoints → Update UI → Hide spinner
```

### 2. Error Recovery
```
Error detected → Show error banner → Auto-retry after 10s → Success clears banner
```

### 3. Data Staleness
```
Last update > 60s → Show "stale" badge → Color fade on cards → Auto-refresh trigger
```

## Accessibility

### WCAG AA Compliance
- Minimum contrast ratio 4.5:1 for text
- Keyboard navigable controls
- Screen reader announcements for status changes
- ARIA labels for all interactive elements

### Screen Reader Support
- Status changes announced via `aria-live`
- Progress bars with `aria-valuenow`
- Data tables with proper headers
- Error messages with `role="alert"`

## Implementation Notes

### 1. Performance
- Debounce refresh requests
- Cache API responses locally
- Lazy load detailed panels
- Virtual scrolling for large tables

### 2. State Management
- React Query for server state
- Zustand for UI state
- Local storage for preferences
- URL params for deep linking

### 3. Testing
- Mock API responses for development
- Storybook for component isolation
- Cypress for E2E testing
- Jest for unit tests

## Future Enhancements

### Phase 2
- Real-time WebSocket connections
- Historical performance charts
- Trade execution controls
- Alert configuration

### Phase 3
- Multi-account support
- Advanced analytics
- Mobile app version
- API documentation integration

### Phase 4
- Custom dashboard layouts
- Third-party integration
- Advanced risk metrics
- Automated reporting

## Security Considerations

### 1. Data Protection
- No sensitive data in URLs
- Secure API communication (HTTPS)
- Input validation and sanitization
- Rate limiting protection

### 2. User Safety
- Clear risk warnings
- Paper trading mode enforced
- Confirmation dialogs for actions
- Audit logging for all operations

### 3. System Integrity
- Read-only by design
- No write operations to trading systems
- Independent system operation
- Graceful degradation on failures
```

## Development Checklist

- [x] Create UnifiedTradingDashboard component
- [x] Design system status cards
- [x] Implement portfolio summary
- [x] Create arbitrage opportunities table
- [x] Add system architecture panel
- [x] Implement error handling
- [x] Add responsive design
- [x] Create trading page route
- [x] Update navigation sidebar
- [ ] Add real-time updates (WebSocket)
- [ ] Implement historical charts
- [ ] Add export functionality
- [ ] Create mobile app version
- [ ] Add comprehensive testing
- [ ] Implement user preferences
- [ ] Add dark/light theme support