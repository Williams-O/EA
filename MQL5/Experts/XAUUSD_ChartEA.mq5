//+------------------------------------------------------------------+
//| XAUUSD_ChartEA.mq5                                               |
//| Native MT5 chart-attached foundation for the XAUUSD EA.           |
//| Phase 1 only: broker/chart detection and read-only market data.   |
//+------------------------------------------------------------------+
#property strict
#property version   "1.000"
#property description "XAUUSD chart-attached EA foundation (read-only; no order execution)."

input bool InpAllowManualGoldOverride = false; // Allow a non-standard gold symbol after manual review
input int  InpWarmupBars               = 100;   // Closed bars to request during initialization

string   g_broker_company = "";
string   g_broker_server  = "";
string   g_symbol         = "";
ENUM_TIMEFRAMES g_timeframe = PERIOD_CURRENT;
datetime g_last_closed_bar = 0;

//+------------------------------------------------------------------+
bool IsGoldSymbol(const string symbol)
{
   string upper_symbol = symbol;
   StringToUpper(upper_symbol);

   string base_currency = SymbolInfoString(symbol, SYMBOL_CURRENCY_BASE);
   string profit_currency = SymbolInfoString(symbol, SYMBOL_CURRENCY_PROFIT);
   StringToUpper(base_currency);
   StringToUpper(profit_currency);

   // If broker currency metadata exists, require an exact XAU/USD contract.
   // Do not let a generic GOLD name override contradictory metadata.
   if(base_currency != "" || profit_currency != "")
      return (base_currency == "XAU" && profit_currency == "USD");

   // Name fallback is permitted only when currency metadata is unavailable.
   return (StringFind(upper_symbol, "XAUUSD") >= 0 ||
           StringFind(upper_symbol, "GOLD") >= 0);
}

//+------------------------------------------------------------------+
bool ReadAndValidateSymbolSpecifications()
{
   long digits = 0;
   long stops_level = 0;
   long freeze_level = 0;
   double point = 0.0;
   double tick_size = 0.0;
   double tick_value = 0.0;
   double contract_size = 0.0;
   double volume_min = 0.0;
   double volume_max = 0.0;
   double volume_step = 0.0;

   if(!SymbolInfoInteger(g_symbol, SYMBOL_DIGITS, digits) ||
      !SymbolInfoInteger(g_symbol, SYMBOL_TRADE_STOPS_LEVEL, stops_level) ||
      !SymbolInfoInteger(g_symbol, SYMBOL_TRADE_FREEZE_LEVEL, freeze_level) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_POINT, point) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_TRADE_TICK_SIZE, tick_size) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_TRADE_TICK_VALUE, tick_value) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_TRADE_CONTRACT_SIZE, contract_size) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_VOLUME_MIN, volume_min) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_VOLUME_MAX, volume_max) ||
      !SymbolInfoDouble(g_symbol, SYMBOL_VOLUME_STEP, volume_step))
   {
      Print("INIT FAILED: MT5 could not read all required symbol specifications. Error=", GetLastError());
      return false;
   }

   if(point <= 0.0 || tick_size <= 0.0 || tick_value <= 0.0 ||
      contract_size <= 0.0 || volume_min <= 0.0 ||
      volume_max < volume_min || volume_step <= 0.0 || digits < 0 ||
      stops_level < 0 || freeze_level < 0)
   {
      Print("INIT FAILED: broker returned invalid or incomplete symbol specifications.");
      return false;
   }

   PrintFormat("Gold symbol specifications: symbol=%s digits=%d point=%g tick_size=%g tick_value=%g contract_size=%g volume_min=%g volume_max=%g volume_step=%g stops_level=%d freeze_level=%d",
               g_symbol, (int)digits, point, tick_size, tick_value,
               contract_size, volume_min, volume_max, volume_step,
               (int)stops_level, (int)freeze_level);
   PrintFormat("Currencies: base=%s profit=%s margin=%s",
               SymbolInfoString(g_symbol, SYMBOL_CURRENCY_BASE),
               SymbolInfoString(g_symbol, SYMBOL_CURRENCY_PROFIT),
               SymbolInfoString(g_symbol, SYMBOL_CURRENCY_MARGIN));
   return true;
}

//+------------------------------------------------------------------+
bool ValidateClosedMarketData()
{
   if(InpWarmupBars < 2)
   {
      Print("INIT FAILED: InpWarmupBars must be at least 2.");
      return false;
   }

   MqlRates closed_rates[];
   ArraySetAsSeries(closed_rates, true);

   // Start at shift 1: shift 0 is the still-forming candle.
   int copied = CopyRates(g_symbol, g_timeframe, 1, InpWarmupBars, closed_rates);
   if(copied < 2)
   {
      PrintFormat("INIT FAILED: insufficient closed candle history for %s %s. Copied=%d Error=%d",
                  g_symbol, EnumToString(g_timeframe), copied, GetLastError());
      return false;
   }

   for(int i = 0; i < copied; i++)
   {
      const MqlRates bar = closed_rates[i];
      if(bar.time <= 0 || !MathIsValidNumber(bar.open) ||
         !MathIsValidNumber(bar.high) || !MathIsValidNumber(bar.low) ||
         !MathIsValidNumber(bar.close) || bar.open <= 0.0 ||
         bar.high <= 0.0 || bar.low <= 0.0 || bar.close <= 0.0 ||
         bar.high < MathMax(bar.open, bar.close) ||
         bar.low > MathMin(bar.open, bar.close) ||
         bar.high < bar.low)
      {
         PrintFormat("INIT FAILED: invalid OHLC data at copied bar index %d.", i);
         return false;
      }
   }

   g_last_closed_bar = closed_rates[0].time;
   PrintFormat("Market data ready: %s %s; validated %d closed bars. Latest closed bar (broker chart time)=%s",
               g_symbol, EnumToString(g_timeframe), copied,
               TimeToString(g_last_closed_bar, TIME_DATE|TIME_MINUTES));
   return true;
}

//+------------------------------------------------------------------+
int OnInit()
{
   g_broker_company = AccountInfoString(ACCOUNT_COMPANY);
   g_broker_server  = AccountInfoString(ACCOUNT_SERVER);
   g_symbol         = _Symbol;
   g_timeframe      = (ENUM_TIMEFRAMES)_Period;

   PrintFormat("XAUUSD Chart EA starting. Broker=%s Server=%s AccountCurrency=%s",
               g_broker_company, g_broker_server,
               AccountInfoString(ACCOUNT_CURRENCY));
   PrintFormat("Chart context: symbol=%s timeframe=%s terminal_build=%d",
               g_symbol, EnumToString(g_timeframe),
               (int)TerminalInfoInteger(TERMINAL_BUILD));

   if(!SymbolSelect(g_symbol, true))
   {
      PrintFormat("INIT FAILED: could not select chart symbol %s. Error=%d",
                  g_symbol, GetLastError());
      return INIT_FAILED;
   }

   if(!IsGoldSymbol(g_symbol) && !InpAllowManualGoldOverride)
   {
      PrintFormat("INIT FAILED: chart symbol %s was not confidently identified as gold. Attach to the broker's gold chart, or enable InpAllowManualGoldOverride only after manually verifying the instrument.",
                  g_symbol);
      return INIT_FAILED;
   }

   if(!IsGoldSymbol(g_symbol) && InpAllowManualGoldOverride)
      Print("WARNING: manual gold-symbol override enabled. Verify this instrument is the broker's XAUUSD gold contract.");

   if(!ReadAndValidateSymbolSpecifications())
      return INIT_FAILED;

   if(!ValidateClosedMarketData())
      return INIT_FAILED;

   Print("Initialization successful. READ-ONLY MODE: this build contains no order placement or modification code.");
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnTick()
{
   // The EA follows the chart it is attached to. No signal generation or
   // trade execution is implemented in this Phase 1 foundation.
   MqlRates latest_closed[];
   ArraySetAsSeries(latest_closed, true);
   if(CopyRates(g_symbol, g_timeframe, 1, 1, latest_closed) != 1)
      return;

   if(latest_closed[0].time != g_last_closed_bar)
   {
      g_last_closed_bar = latest_closed[0].time;
      PrintFormat("New closed candle observed: %s %s at %s",
                  g_symbol, EnumToString(g_timeframe),
                  TimeToString(g_last_closed_bar, TIME_DATE|TIME_MINUTES));
   }
}
//+------------------------------------------------------------------+
