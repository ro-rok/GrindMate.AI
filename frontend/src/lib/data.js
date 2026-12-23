// Shared evolution data. Everything here is synthetic. Shapes follow the production screens
// (Analytics, Profile, AdminPortal) read on master @ 9efbcf4; values are invented samples.
export * from './fixtures.js';
import { QUESTIONS, COMPANIES, ANCHOR } from './fixtures.js';

// Original one-line paraphrases so discovery is useful. Only Two Sum carries full content.
export const BRIEFS = Object.freeze({
  'two-sum': 'Find the two positions whose values add up to a target.',
  'add-two-numbers': 'Add two numbers stored digit by digit in linked lists.',
  'longest-substring': 'Find the longest run of characters with no repeats.',
  'median-two-arrays': 'Find the middle value across two sorted arrays.',
  'lru-cache': 'Design a fixed-size cache that drops what was used longest ago.',
  'number-of-islands': 'Count the separate land masses in a grid.',
  'valid-parentheses': 'Decide whether every bracket is closed in the right order.',
  'merge-intervals': 'Combine ranges that overlap into as few as possible.',
  'trapping-rain-water': 'Work out how much water settles between bars.',
  'word-ladder': 'Get from one word to another, one letter at a time.',
  'binary-tree-level-order': 'List a tree’s values one level at a time.',
  'clone-graph': 'Copy a connected graph without sharing any node.',
  'reverse-linked-list': 'Turn a linked list around so it runs backwards.',
  atoi: 'Read a whole number out of messy text.',
  'max-profit': 'Pick one day to buy and a later one to sell.',
  'design-hit-counter': 'Count the events of the last five minutes.',
  'min-window-substring': 'Find the shortest slice that contains every needed character.',
  'top-k-frequent': 'Return the values that occur most often.',
  'course-schedule': 'Decide whether prerequisites can all be met.',
  'two-sum-ii': 'Find a pair that reaches a target when the input is already sorted.',
  'group-anagrams': 'Group words made from the same letters.',
  'kth-largest': 'Find the kth largest value without sorting everything.'
});
export const question = (slug) => QUESTIONS.find((q) => q.slug === slug);
export const company = (slug) => COMPANIES.find((c) => c.slug === slug);
export const questionsFor = (slug) => QUESTIONS.filter((q) => q.company === slug);
export const hasFullContent = (slug) => slug === ANCHOR.slug;
export const topicLabel = (t) => ({ dp: 'dynamic programming', bfs: 'BFS', dfs: 'DFS' }[t] || t.replace(/-/g, ' '));
export const STATE_LABEL = Object.freeze({ not_started: 'Not started', attempting: 'Attempting', stuck: 'Stuck', solved: 'Solved', review: 'In review' });
export const COMPANY_GROUPS = Object.freeze([['top', 'Top'], ['quant', 'Quant'], ['india', 'India'], ['all', 'All']]);
export const TIMEFRAMES = Object.freeze([['30_days', '30 days', 30], ['90_days', '3 months', 90], ['180_days', '6 months', 180], ['all', 'All time', Infinity]]);
export const SORTS = Object.freeze([['frequency', 'Most asked'], ['recency', 'Most recent'], ['difficulty', 'Easiest first'], ['title', 'Title A–Z']]);

export function starterFor(slug, lang) {
  if (slug === ANCHOR.slug) return ANCHOR.starterCode[lang];
  return lang === 'python' ? 'class Solution:\n    def solve(self):\n        pass\n' : 'function solve() {\n  \n}\n';
}

// ---- Analytics (production: stats, streak + calendar, difficulty, weak topics) ----
export const ANALYTICS = Object.freeze({
  totals: { totalSolved: 18, attempted: 31, solvedToday: 1, minutesToday: 32, minutesThisWeek: 214 },
  difficulty: [{ key: 'easy', solved: 9, attempted: 11 }, { key: 'medium', solved: 8, attempted: 16 }, { key: 'hard', solved: 1, attempted: 4 }],
  weakTopics: [
    { topic: 'dynamic-programming', solved: 1, attempts: 5 },
    { topic: 'graphs', solved: 2, attempts: 6 },
    { topic: 'sliding-window', solved: 2, attempts: 5 }
  ],
  // minutes practised on each of the last 28 days, oldest first; last seven sum to 214
  days: [0, 18, 0, 25, 40, 0, 0, 22, 31, 0, 0, 45, 12, 0, 0, 28, 0, 36, 20, 0, 0, 0, 41, 18, 37, 30, 56, 32],
  streak: { current: 6, longest: 9 }
});
export const DIFFICULTY_NOTE = 'Counts of questions you logged. Not a score.';

// ---- Profile / BYOK (production: Account Summary, Settings, Security Question, BYOK, Danger Zone) ----
export const PROFILE = Object.freeze({
  email: 'sample.learner@example.com', role: 'user', timezone: 'Asia/Kolkata',
  timezones: ['UTC', 'America/New_York', 'America/Chicago', 'America/Denver', 'America/Los_Angeles', 'Europe/London', 'Europe/Paris', 'Asia/Kolkata', 'Asia/Tokyo', 'Australia/Sydney'],
  budget: { requestsPerDay: 30, tokensPerDay: 25000 }
});
export const SECURITY_QUESTIONS = Object.freeze(['What was the name of your first pet?', 'In what city were you born?', 'What is your favourite book?', 'What was the make of your first car?']);
// Only Two Sum has scripted hint levels, so only it can show opened levels.
export const TUTOR_HISTORY = Object.freeze([
  { slug: 'two-sum', mode: 'socratic', turns: 3, hints: 2, daysAgo: 1 },
  { slug: 'number-of-islands', mode: 'interviewer', turns: 5, hints: 0, daysAgo: 3 },
  { slug: 'lru-cache', mode: 'code_review', turns: 2, hints: 0, daysAgo: 5 },
  { slug: 'valid-parentheses', mode: 'eli5', turns: 1, hints: 0, daysAgo: 8 }
]);

// ---- Admin (production: AdminPortal tabs + AdminDashboard) ----
export const ADMIN = Object.freeze({
  tabs: [['dashboard', 'Dashboard'], ['import', 'Import'], ['company-import', 'Company import'], ['companies', 'Companies'], ['questions', 'Questions'], ['logs', 'Logs']],
  stats: [['Total users', 128], ['Questions solved', 2140], ['Tutor sessions', 612], ['API requests today', 347], ['Active users today', 41]],
  topUsers: [['learner-041', 96], ['learner-007', 88], ['learner-112', 71], ['learner-023', 64], ['learner-090', 59]],
  imports: [['amazon-questions.csv', 'Completed', '12 rows'], ['google-questions.csv', 'Completed', '2 rows'], ['legacy-companies.csv', 'Failed', 'Missing column: slug']],
  logs: [['09:41:07', 'info', 'Import finished: amazon-questions.csv'], ['09:38:52', 'warn', 'Tutor budget reached for learner-023'], ['09:12:30', 'error', 'Import failed: legacy-companies.csv'], ['08:55:01', 'info', 'Company added: Airbnb']]
});

// ---- Page facts used by every concept, so claims stay identical ----
export const FAQ = Object.freeze([
  ['Is GrindMate.AI free?', 'Yes. There are no paid plans. The AI tutor has a daily budget of 30 requests and 25,000 tokens; adding your own Groq key lifts it.'],
  ['Does it run my code?', 'No. The editor is plain text. There is no code runner, test suite or judge.'],
  ['Will it tell me if my answer is correct?', 'No. Nothing is graded. You can ask the tutor’s Code review mode for comments, and you decide whether to log a question as solved or stuck.'],
  ['How do the hints work?', 'Six levels in a fixed order: Clarify Constraints, Identify Pattern, High-Level Approach, Pseudocode, Code Skeleton, Full Solution. Each unlocks after the one before it, and code only appears from level 5.'],
  ['Is my draft saved?', 'Yes, in this browser, as you type. It is not sent to your account, so it won’t follow you to another device.'],
  ['Which companies are covered?', 'Open Questions to see the full list. It changes when the lists are updated.'],
  ['Is there a mobile app?', 'No. GrindMate.AI is a web app, and it is laid out for phones too.'],
  ['What if I forget my password?', 'Enter your email, answer your security question and choose a new password. It relies on the optional security question you set at sign-up.'],
  ['Are the AI replies here real?', 'In the workspace, yes. They come from a hosted model and can be wrong. Examples on these pages are written in advance and labelled.']
]);
export const NOT_DONE = Object.freeze([
  ['Run your code', 'There is no runner or judge. Talk your thinking through with the tutor, or paste into LeetCode yourself.'],
  ['Grade you', 'No mastery scores and no readiness verdicts. You log solved or stuck.'],
  ['Rank you', 'No leaderboards, badges or achievements.'],
  ['Charge you', 'There are no paid plans. The tutor has a daily budget; your own key lifts it.']
]);
export const LOOP = Object.freeze([
  ['Pick a company', 'Browse Top, Quant, India or All, or search by name. Each company has its own list.', '/companies'],
  ['Narrow the list', 'Timeframe, difficulty, topics, search and sort. Random question picks from what is left.', '/companies/amazon'],
  ['Write an attempt', 'The problem stays in view while you draft. The editor is plain text and nothing runs.', '/focus/two-sum'],
  ['Ask for one level of help', 'Six levels in order, or a question to the tutor in one of four modes.', '/focus/two-sum'],
  ['Log how it went', 'Solved, stuck, or just close. You decide; nothing grades you.', '/focus/two-sum'],
  ['Look back', 'Time practised, topics you find hard, and today’s tutor budget.', '/dashboard']
]);
