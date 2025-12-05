#!/usr/bin/env tsx
/**
 * Debug script for MoneyPuck game JSON.
 *
 * Usage:
 *   tsx scripts/debug-moneypuck-game.ts [gameId] [goodGameId]
 *
 * Defaults:
 *   gameId     = 2025020405 (OTT @ DAL)
 *   goodGameId = 2023020001 (example historical game)
 */

const DEFAULT_GAME_ID = process.argv[2] || '2025020405';
const DEFAULT_GOOD_GAME_ID = process.argv[3] || '2023020001';

const BROWSER_HEADERS: Record<string, string> = {
  Accept: 'application/json, text/javascript, */*;q=0.01',
  'User-Agent':
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
  Referer: 'https://moneypuck.com/g.htm?id=PLACEHOLDER',
  'X-Requested-With': 'XMLHttpRequest',
};

async function fetchWithLogging(url: string, options: RequestInit & { label: string }) {
  const { label, ...init } = options;
  console.log(`\n=== ${label} ===`);
  console.log(`URL: ${url}`);

  try {
    const res = await fetch(url, init);
    const contentType = res.headers.get('content-type') || 'unknown';
    const statusLine = `${res.status} ${res.statusText}`;
    const text = await res.text();
    const snippet = text.slice(0, 300).replace(/\s+/g, ' ').trim();

    console.log(`Status: ${statusLine}`);
    console.log(`Content-Type: ${contentType}`);

    if (!res.ok) {
      console.log(`Body snippet (${Math.min(300, text.length)} chars):`);
      console.log(snippet || '[empty body]');
    } else {
      console.log(`Body snippet (${Math.min(300, text.length)} chars):`);
      console.log(snippet || '[empty body]');
    }

    return { res, text, contentType };
  } catch (err: any) {
    console.error(`Request failed:`, err?.message || String(err));
    return null;
  }
}

async function step1Confirm404(gameId: string) {
  const url = `https://moneypuck.com/moneypuck/playerData/gameJson/${gameId}.json`;
  const headers = { ...BROWSER_HEADERS, Referer: `https://moneypuck.com/g.htm?id=${gameId}` };

  const result = await fetchWithLogging(url, {
    label: `STEP 1: Primary gameJson for ${gameId}`,
    headers,
  });

  if (!result) return;

  if (result.res.status === 404) {
    const isHtml = result.contentType.includes('text/html');
    if (isHtml) {
      console.log(
        `\nMoneyPuck gameJson ${gameId}.json → 404 (HTML Not Found page or similar).`
      );
    } else {
      console.log(`\nMoneyPuck gameJson ${gameId}.json → 404 (non-HTML content).`);
    }
  }
}

async function step2CompareWithGoodGame(goodGameId: string) {
  console.log(`\n\n===== STEP 2: Compare with known-good gameId ${goodGameId} =====`);

  const url = `https://moneypuck.com/moneypuck/playerData/gameJson/${goodGameId}.json`;
  const headers = {
    ...BROWSER_HEADERS,
    Referer: `https://moneypuck.com/g.htm?id=${goodGameId}`,
  };

  const result = await fetchWithLogging(url, {
    label: `Known-good gameJson for ${goodGameId}`,
    headers,
  });

  if (!result) return;

  const { res, text, contentType } = result;
  if (res.ok && contentType.includes('application/json')) {
    try {
      const json = JSON.parse(text);
      if (Array.isArray(json) && json.length > 0) {
        const sample = json[0];
        const keys = Object.keys(sample).slice(0, 15);
        console.log(`\nGood gameJson appears valid JSON array with sample keys: ${keys.join(', ')}`);
      } else {
        console.log(`\nGood gameJson JSON parsed but is not a non-empty array.`);
      }
    } catch (e: any) {
      console.log(`\nFailed to parse good gameJson as JSON: ${e?.message || e}`);
    }
  } else {
    console.log(`\nCould not confirm any working gameJson for ${goodGameId}.`);
  }
}

async function step3InspectHtml(gameId: string) {
  console.log(`\n\n===== STEP 3: Inspect HTML for game ${gameId} =====`);
  const url = `https://moneypuck.com/g.htm?id=${gameId}`;

  const result = await fetchWithLogging(url, {
    label: `Game HTML for ${gameId}`,
  });

  if (!result) return null;

  const { text } = result;

  const findings: { label: string; matches: string[] }[] = [];

  function collect(label: string, regex: RegExp) {
    const matches = new Set<string>();
    let m: RegExpExecArray | null;
    while ((m = regex.exec(text)) !== null) {
      matches.add(m[0]);
    }
    findings.push({ label, matches: Array.from(matches) });
  }

  collect('gameJson URLs', /playerData\/gameJson\/[A-Za-z0-9_\-]+\.json/g);
  collect('any .json URLs', /playerData\/[A-Za-z0-9_/\-]+\.json/g);
  collect('gameId variables', /gameId\s*[:=]\s*['\"]?([0-9]{10})['\"]?/g);
  collect('gameID variables', /gameID\s*[:=]\s*['\"]?([0-9]{10})['\"]?/g);

  console.log('\nHTML search findings:');
  for (const f of findings) {
    console.log(`- ${f.label}:`);
    if (f.matches.length === 0) {
      console.log('  (none)');
    } else {
      for (const m of f.matches) {
        console.log(`  ${m}`);
      }
    }
  }

  const altUrls = new Set<string>();
  findings
    .filter((f) => f.label.includes('URLs'))
    .forEach((f) => f.matches.forEach((m) => altUrls.add(m.startsWith('http') ? m : `https://moneypuck.com/${m}`)));

  const gameIdMatches = new Set<string>();
  findings
    .filter((f) => f.label.includes('gameId'))
    .forEach((f) => f.matches.forEach((m) => {
      const digits = m.match(/([0-9]{10})/);
      if (digits) gameIdMatches.add(digits[1]);
    }));

  console.log('\nDerived alternate JSON URLs from HTML (if any):');
  if (altUrls.size === 0) {
    console.log('  (none found)');
  } else {
    for (const u of altUrls) console.log(`  ${u}`);
  }

  console.log('\nDerived alternate 10-digit IDs from HTML (if any):');
  if (gameIdMatches.size === 0) {
    console.log('  (none found)');
  } else {
    for (const id of gameIdMatches) console.log(`  ${id}`);
  }

  return { altUrls: Array.from(altUrls), altIds: Array.from(gameIdMatches) };
}

async function step4TryVariants(gameId: string, htmlAltUrls: string[]) {
  console.log(`\n\n===== STEP 4: Try controlled list of alternative JSON paths for ${gameId} =====`);

  const variants: string[] = [];

  variants.push(`https://moneypuck.com/moneypuck/playerData/gameJson/${gameId}.json`);

  const leadingZeroVariant = gameId.length === 10 ? `0${gameId}` : null;
  if (leadingZeroVariant) {
    variants.push(`https://moneypuck.com/moneypuck/playerData/gameJson/${leadingZeroVariant}.json`);
  }

  variants.push(`https://moneypuck.com/moneypuck/playerData/gameJson/${gameId}_goalies.json`);
  variants.push(`https://moneypuck.com/moneypuck/playerData/gameJson/${gameId}_skater.json`);

  for (const u of htmlAltUrls) {
    if (!variants.includes(u)) variants.push(u);
  }

  const headers = { ...BROWSER_HEADERS, Referer: `https://moneypuck.com/g.htm?id=${gameId}` };

  let any200 = false;

  for (const url of variants) {
    const result = await fetchWithLogging(url, {
      label: `Variant JSON attempt for ${gameId}`,
      headers,
    });
    if (!result) continue;

    if (result.res.ok) {
      any200 = true;
    }
  }

  if (!any200) {
    console.log(`\nAll tested MoneyPuck JSON endpoints for ${gameId} returned non-200 (likely 404).`);
  }
}

async function step5ConfirmMapping(gameId: string) {
  console.log(`\n\n===== STEP 5: Confirm gameId mapping for ${gameId} =====`);
  const url = `https://moneypuck.com/g.htm?id=${gameId}`;

  const result = await fetchWithLogging(url, {
    label: `Re-check HTML for gameId mapping ${gameId}`,
  });
  if (!result) return;

  const { text } = result;

  const idPatterns = [
    /var\s+gameId\s*=\s*['\"]?([0-9]{10})['\"]?/,
    /var\s+gameID\s*=\s*['\"]?([0-9]{10})['\"]?/,
    /nhlGamePk\s*[:=]\s*['\"]?([0-9]{10})['\"]?/, 
  ];

  const foundIds = new Set<string>();
  for (const re of idPatterns) {
    let m: RegExpExecArray | null;
    const globalRe = new RegExp(re.source, 'g');
    while ((m = globalRe.exec(text)) !== null) {
      if (m[1]) foundIds.add(m[1]);
    }
  }

  if (foundIds.size === 0) {
    console.log('No alternate numeric IDs found; page appears to use only the provided id or embeds data differently.');
  } else {
    console.log('Found possible mapped IDs in HTML:');
    for (const id of foundIds) console.log(`  ${id}`);

    for (const id of foundIds) {
      const altUrl = `https://moneypuck.com/moneypuck/playerData/gameJson/${id}.json`;
      await fetchWithLogging(altUrl, {
        label: `Attempt using mapped id ${id}`,
        headers: {
          ...BROWSER_HEADERS,
          Referer: `https://moneypuck.com/g.htm?id=${gameId}`,
        },
      });
    }
  }
}

async function main() {
  const gameId = DEFAULT_GAME_ID;
  const goodGameId = DEFAULT_GOOD_GAME_ID;

  console.log(`Debugging MoneyPuck JSON for target gameId=${gameId} (goodGameId=${goodGameId})`);

  await step1Confirm404(gameId);
  await step2CompareWithGoodGame(goodGameId);
  const htmlInfo = await step3InspectHtml(gameId);
  await step4TryVariants(gameId, htmlInfo?.altUrls ?? []);
  await step5ConfirmMapping(gameId);

  console.log('\n===== Debug script complete =====');
}

main().catch((err) => {
  console.error('Fatal error in debug script:', err);
  process.exit(1);
});

