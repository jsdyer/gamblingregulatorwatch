// Inputs in whole pounds. Results in pence, including fractional pounds of duty.
export function compare(amounts) {
  if (!Array.isArray(amounts) || amounts.length !== 3 ||
      !amounts.every(n => Number.isSafeInteger(n) && n >= 0 && n <= 1e12)) return null;
  const [stakes, prizes, loss] = amounts;
  const gross = stakes - prizes;
  const taxable = Math.max(gross - loss, 0);
  const carry = Math.max(loss - gross, 0);
  const rates = [21, 40].map(rate => ({
    rate, tax: taxable * rate, remaining: gross * 100 - taxable * rate
  }));
  return {stakes, prizes, gross, taxable, carry, rates};
}
