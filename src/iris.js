import { period, profitAndLoss, receivables } from './data.js';

const aud = (n) => `$${n.toLocaleString('en-AU')}`;
const periodLabel = `1 Dec 2025 to 27 Nov 2026`;

// Classifies a question into an intent and answers it from the company file.
export function answer(question) {
  const q = question.toLowerCase();

  if (/(profit|margin)/.test(q)) {
    const margin = ((profitAndLoss.netProfit / profitAndLoss.income) * 100).toFixed(1);
    return {
      intent: 'profit',
      outcome: 'answered',
      text: `Net profit for ${periodLabel} was ${aud(profitAndLoss.netProfit)}, a ${margin}% margin on income of ${aud(profitAndLoss.income)}.`,
      nextStep: 'open_profit_and_loss',
    };
  }

  if (/(overdue|owe|receivable|chase)/.test(q)) {
    return {
      intent: 'receivables',
      outcome: 'answered',
      text: `You are owed ${aud(receivables.total)}. ${receivables.overdueInvoiceCount} invoices worth ${aud(receivables.overdueOver30Days)} are more than 30 days overdue.`,
      nextStep: 'send_invoice_reminders',
    };
  }

  if (/(wage|super|payroll)/.test(q)) {
    const total = profitAndLoss.wages + profitAndLoss.superannuation;
    return {
      intent: 'payroll',
      outcome: 'answered',
      text: `Wages and super for ${periodLabel} were ${aud(total)} (${aud(profitAndLoss.wages)} wages and ${aud(profitAndLoss.superannuation)} super).`,
      nextStep: 'open_payroll_report',
    };
  }

  if (/^how (do|can) i/.test(q)) {
    return {
      intent: 'how_to',
      outcome: 'answered',
      text: 'Here are the steps in MYOB Business, with a link to the help article.',
      nextStep: 'open_help_article',
    };
  }

  return {
    intent: 'other',
    outcome: 'refused',
    text: 'That is outside what I can help with.',
    nextStep: null,
  };
}

export { period };
