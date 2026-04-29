import { render, screen, waitFor } from '@testing-library/react'
import { UnifiedTradingDashboard } from './unified-trading-dashboard'
import '@testing-library/jest-dom'

// Mock fetch globally
global.fetch = jest.fn()

describe('UnifiedTradingDashboard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders loading state initially', () => {
    render(<UnifiedTradingDashboard />)
    
    // Should show loading skeletons
    expect(screen.getByText('Unified Trading System')).toBeInTheDocument()
    expect(screen.getAllByRole('status')).toHaveLength(4) // 3 cards + 1 table skeleton
  })

  it('renders error state when API fails', async () => {
    ;(global.fetch as jest.Mock).mockRejectedValue(new Error('Network error'))
    
    render(<UnifiedTradingDashboard />)
    
    await waitFor(() => {
      expect(screen.getByText(/Unable to connect to trading systems/i)).toBeInTheDocument()
    })
  })

  it('renders data successfully', async () => {
    const mockData = {
      status: {
        alphaCortex: {
          online: true,
          mode: 'paper',
          equity: 34.89,
          cash: 34.84,
          positions: 5,
          openOrders: 0,
          scheduler: 'RUNNING'
        },
        arbitrageMachine: {
          online: true,
          aiStatus: 'RUNNING',
          profit: 0,
          opportunities: 0
        },
        smartPortfolio: {
          online: true,
          marketRegime: 'bullish',
          regimeScore: 75
        },
        lastUpdated: new Date().toISOString()
      },
      portfolio: {
        totalValue: 1000,
        breakdown: {
          alpaca: 500,
          crypto: 300,
          arbitrage: 200
        },
        dailyChange: 50,
        dailyChangePercent: 5
      },
      arbitrage: {
        activeSymbols: ['BTC', 'ETH'],
        opportunities: []
      }
    }

    ;(global.fetch as jest.Mock).mockImplementation((url: string) => {
      if (url.includes('/unified/status')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockData.status)
        })
      }
      if (url.includes('/unified/portfolio')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockData.portfolio)
        })
      }
      if (url.includes('/unified/arb')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockData.arbitrage)
        })
      }
      return Promise.reject(new Error('Not found'))
    })

    render(<UnifiedTradingDashboard />)
    
    await waitFor(() => {
      // Check system cards are rendered
      expect(screen.getByText('AlphaCortex')).toBeInTheDocument()
      expect(screen.getByText('ArbitrageMachine')).toBeInTheDocument()
      expect(screen.getByText('SmartPortfolio')).toBeInTheDocument()
      
      // Check portfolio is displayed
      expect(screen.getByText('$1,000.00')).toBeInTheDocument()
      expect(screen.getByText('+$50.00')).toBeInTheDocument()
    })
  })

  it('handles refresh button click', async () => {
    const mockFetch = jest.fn()
    ;(global.fetch as jest.Mock).mockImplementation(mockFetch)
    
    render(<UnifiedTradingDashboard />)
    
    // Wait for initial load
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalled()
    })
    
    const refreshButton = screen.getByRole('button', { name: /refresh/i })
    refreshButton.click()
    
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(4) // Initial 3 calls + refresh
    })
  })
})