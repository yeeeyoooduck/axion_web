import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import type { AccountTradeRow } from '../api';

export interface Position {
  id: number;
  symbol: string;
  type: 'long' | 'short';
  entryPrice: number;
  amount: number;
  stakeUSDT: number;
  leverage: number;
  openTime: number;
  status: 'open' | 'closed';
  closePrice: number | null;
  closeTime: number | null;
  pnlUSDT: number | null;
  pnlPct: number | null;
}

export function positionMarginUSDT(pos: Position): number {
  if (Number.isFinite(pos.stakeUSDT) && pos.stakeUSDT > 0) return pos.stakeUSDT;
  return (pos.entryPrice * pos.amount) / pos.leverage;
}

export function symbolToInstId(symbol: string): string {
  if (symbol.includes('-')) return symbol;
  if (symbol.endsWith('USDT')) return `${symbol.slice(0, -4)}-USDT`;
  return symbol;
}

export function positionAmountBtc(pos: Position): number {
  if (Number.isFinite(pos.amount) && pos.amount > 0) return pos.amount;
  const margin = positionMarginUSDT(pos);
  if (pos.entryPrice <= 0 || pos.leverage <= 0) return 0;
  return (margin * pos.leverage) / pos.entryPrice;
}

export function computeOpenPositionPnl(
  pos: Position,
  markPrice: number,
): { pnlUSDT: number; pnlPct: number } {
  const amount = positionAmountBtc(pos);
  const pnlUSDT =
    pos.type === 'long'
      ? (markPrice - pos.entryPrice) * amount
      : (pos.entryPrice - markPrice) * amount;
  const margin = positionMarginUSDT(pos);
  const pnlPct = margin > 0 ? (pnlUSDT / margin) * 100 : 0;
  return { pnlUSDT, pnlPct };
}

export function tradeRowToPosition(row: AccountTradeRow): Position {
  return {
    id: row.id,
    symbol: row.symbol,
    type: row.side,
    entryPrice: row.entry_price,
    amount: row.amount_btc,
    stakeUSDT: row.stake_usdt,
    leverage: row.leverage,
    openTime: new Date(row.opened_at).getTime(),
    status: row.status,
    closePrice: row.close_price,
    closeTime: row.closed_at ? new Date(row.closed_at).getTime() : null,
    pnlUSDT: row.pnl_usdt,
    pnlPct: row.pnl_pct,
  };
}

interface DemoAccountState {
  balanceUSDT: number;
  positions: Position[];
  closedTrades: Position[];
  autoTradingEnabled: boolean;
  autoTradeStakeUSDT: number;
  autoTradeLeverage: number;
}

const initialState: DemoAccountState = {
  balanceUSDT: 10000, // Initial virtual balance
  positions: [],
  closedTrades: [],
  autoTradingEnabled: false,
  autoTradeStakeUSDT: 1000,
  autoTradeLeverage: 10,
};

const demoAccountSlice = createSlice({
  name: 'demoAccount',
  initialState,
  reducers: {
    setAccountSnapshot: (
      state,
      action: PayloadAction<{
        balanceUSDT: number;
        positions: Position[];
        closedTrades?: Position[];
        autoTradingEnabled?: boolean;
        autoTradeStakeUSDT?: number;
        autoTradeLeverage?: number;
      }>,
    ) => {
      state.balanceUSDT = action.payload.balanceUSDT;
      state.positions = action.payload.positions;
      if (action.payload.closedTrades != null) {
        state.closedTrades = action.payload.closedTrades;
      }
      if (action.payload.autoTradingEnabled != null) {
        state.autoTradingEnabled = action.payload.autoTradingEnabled;
      }
      if (action.payload.autoTradeStakeUSDT != null) {
        state.autoTradeStakeUSDT = action.payload.autoTradeStakeUSDT;
      }
      if (action.payload.autoTradeLeverage != null) {
        state.autoTradeLeverage = action.payload.autoTradeLeverage;
      }
    },
    setAutoTrading: (state, action: PayloadAction<boolean>) => {
      state.autoTradingEnabled = action.payload;
    },
  },
});

export const { setAccountSnapshot, setAutoTrading } = demoAccountSlice.actions;
export default demoAccountSlice.reducer;