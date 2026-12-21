const PUNCT = /[^\p{L}\p{N}\s]/gu;
const HAN = /\p{Script=Han}/u;

const MARKS = /\p{M}/gu;

/** Speech engines write "I am" and "I'm" in turns, so both spellings meet in one form. */
const CONTRACTIONS: Array<[RegExp, string]> = [
  [/\bcan't\b/g, "can not"],
  [/\bcannot\b/g, "can not"],
  [/\bwon't\b/g, "will not"],
  [/\bshan't\b/g, "shall not"],
  [/\b(\w+)n't\b/g, "$1 not"],
  [/\bi'm\b/g, "i am"],
  [/\b(you|we|they)'re\b/g, "$1 are"],
  [/\b(i|you|he|she|it|we|they|that|there|who)'ll\b/g, "$1 will"],
  [/\b(i|you|we|they|would|should|could|who)'ve\b/g, "$1 have"],
  [/\b(i|you|he|she|it|we|they|who)'d\b/g, "$1 would"],
  [/\b(it|that|what|there|here|he|she|who|where)'s\b/g, "$1 is"],
  [/\blet's\b/g, "let us"],
  [/\bwanna\b/g, "want to"],
  [/\bgonna\b/g, "going to"],
  [/\bgotta\b/g, "got to"],
];

const NUMBER_WORDS = [
  "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
  "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
];

/** Readings for the lesson characters. Unknown characters stay as themselves. */
const PINYIN: Record<string, string> = {
  你: "ni", 好: "hao", 谢: "xie", 请: "qing", 再: "zai", 见: "jian", 是: "shi", 不: "bu",
  我: "wo", 想: "xiang", 喝: "he", 咖: "ka", 啡: "fei", 这: "zhe", 个: "ge", 多: "duo",
  少: "shao", 钱: "qian", 叫: "jiao", 安: "an", 娜: "na", 从: "cong", 俄: "e", 罗: "luo",
  斯: "si", 来: "lai", 说: "shuo", 一: "yi", 遍: "bian", 认: "ren", 识: "shi", 很: "hen",
  高: "gao", 兴: "xing", 水: "shui", 茶: "cha", 要: "yao", 那: "na", 太: "tai", 贵: "gui",
  了: "le", 便: "pian", 宜: "yi", 苹: "ping", 果: "guo", 杯: "bei", 瓶: "ping", 票: "piao",
  没: "mei", 听: "ting", 懂: "dong", 名: "ming", 字: "zi", 呢: "ne", 北: "bei", 京: "jing",
  会: "hui", 点: "dian", 学: "xue", 中: "zhong", 文: "wen", 明: "ming", 天: "tian", 能: "neng",
  可: "ke", 以: "yi", 护: "hu", 照: "zhao", 去: "qu", 哪: "na", 儿: "er", 登: "deng", 机: "ji",
  口: "kou", 直: "zhi", 走: "zou", 然: "ran", 后: "hou", 左: "zuo", 转: "zhuan", 平: "ping",
  给: "gei", 糖: "tang", 共: "gong", 块: "kuai", 慢: "man", 用: "yong", 坐: "zuo",
  的: "de", 什: "shen", 么: "me", 还: "hai", 别: "bie", 吗: "ma", 号: "hao", 上: "shang",
  午: "wu", 早: "zao", 对: "dui", 起: "qi",
};

const STOP = new Set(["a", "an", "the", "please", "to", "of"]);

export function normalizePhrase(value: string): string {
  let text = (value || "").normalize("NFKC").toLowerCase().replace(/[‘’ʼ`´]/g, "'");
  for (const [pattern, to] of CONTRACTIONS) text = text.replace(pattern, to);
  text = text.replace(/'/g, "").replace(/ß/g, "ss").replace(PUNCT, " ");
  // é, ñ, ü and Chinese tone marks fall back to the plain letter
  text = text.normalize("NFD").replace(MARKS, "");
  text = text.replace(/\b\d{1,2}\b/g, (digits) => NUMBER_WORDS[Number(digits)] ?? digits);
  return text.replace(/\s+/g, " ").trim();
}

function hasHan(value: string): boolean {
  return HAN.test(value);
}

export function toPinyin(value: string): string {
  let out = "";
  for (const char of value) out += PINYIN[char] || char;
  return normalizePhrase(out).replace(/\s+/g, "");
}

function levenshtein(left: string, right: string): number {
  const rows = left.length + 1;
  const cols = right.length + 1;
  const grid = Array.from({ length: rows }, () => new Array<number>(cols).fill(0));
  for (let i = 0; i < rows; i += 1) grid[i][0] = i;
  for (let j = 0; j < cols; j += 1) grid[0][j] = j;
  for (let i = 1; i < rows; i += 1) {
    for (let j = 1; j < cols; j += 1) {
      const cost = left[i - 1] === right[j - 1] ? 0 : 1;
      grid[i][j] = Math.min(grid[i - 1][j] + 1, grid[i][j - 1] + 1, grid[i - 1][j - 1] + cost);
    }
  }
  return grid[left.length][right.length];
}

export function similarity(left: string, right: string): number {
  if (!left && !right) return 1;
  if (!left || !right) return 0;
  const dist = levenshtein(left, right);
  return 1 - dist / Math.max(left.length, right.length);
}

function closeWord(heard: string, wanted: string): boolean {
  if (heard === wanted) return true;
  if (heard.includes(wanted) || wanted.includes(heard)) return true;
  if (Math.min(heard.length, wanted.length) <= 4 && levenshtein(heard, wanted) <= 1) return true;
  return similarity(heard, wanted) >= 0.75;
}

function contentClose(heard: string, target: string): boolean {
  const drop = (token: string) => token && !STOP.has(token);
  const left = heard.split(" ").filter(drop);
  const right = target.split(" ").filter(drop);
  if (!left.length || !right.length) return false;
  const [small, large] = left.length <= right.length ? [left, right] : [right, left];
  const hits = small.filter((token) => large.some((other) => closeWord(token, other))).length;
  return hits / small.length >= 0.75;
}

function sameEnough(heard: string, target: string): boolean {
  if (!heard || !target) return false;
  const compact = (value: string) => value.replace(/\s/g, "");
  if (heard.includes(target) || target.includes(heard) || compact(heard).includes(compact(target)) || compact(target).includes(compact(heard))) {
    return true;
  }
  const heardTokens = heard.split(" ").filter(Boolean);
  const need = target.split(" ").filter(Boolean);
  if (need.length) {
    const bag = new Set(heardTokens);
    const hits = need.filter((token) => bag.has(token)).length;
    if (hits / need.length >= 0.6) return true;
  }
  if (similarity(compact(heard), compact(target)) >= 0.75) return true;
  return contentClose(heard, target);
}

export function phraseHit(heard: string, target: string): boolean {
  const a = normalizePhrase(heard);
  const b = normalizePhrase(target);
  if (sameEnough(a, b)) return true;
  if (hasHan(heard) || hasHan(target)) return sameEnough(toPinyin(heard), toPinyin(target));
  return false;
}
