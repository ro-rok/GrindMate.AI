export const PRODUCT = Object.freeze({
  name: 'GrindMate.AI',
  category: 'company-targeted LeetCode/DSA interview practice',
  platform: 'web-first',
  aiProviderNote: 'Groq-hosted Llama 3.1 8B in production; simulated here',
  sample: true
});

export const SIMULATED_LABEL = 'Scripted sample — not live AI output';

export const HINT_LEVELS = Object.freeze([
  { level: 1, key: 'clarify_constraints', name: 'Clarify Constraints', description: 'Ask clarifying questions about edge cases' },
  { level: 2, key: 'identify_pattern', name: 'Identify Pattern', description: 'Guide user to recognize the problem-solving pattern' },
  { level: 3, key: 'high_level_approach', name: 'High-Level Approach', description: 'Provide algorithmic steps without implementation details' },
  { level: 4, key: 'pseudocode', name: 'Pseudocode', description: 'Provide language-agnostic pseudocode structure' },
  { level: 5, key: 'code_skeleton', name: 'Code Skeleton', description: "Provide code structure in user's preferred language with TODOs" },
  { level: 6, key: 'full_solution', name: 'Full Solution', description: 'Provide complete, working code with comments' }
]);
export const HINT_MODEL_NOTE = 'Levels unlock sequentially; code only appears from level 5.';

export const TUTOR_MODES = Object.freeze([
  { key: 'socratic', label: 'Socratic' },
  { key: 'eli5', label: 'Explain simply (ELI5)' },
  { key: 'interviewer', label: 'Interviewer' },
  { key: 'code_review', label: 'Code review' }
]);

export const SESSION_STATES = Object.freeze(['not_started', 'attempting', 'stuck', 'solved', 'review']);
export const OUTCOMES = Object.freeze(['solved', 'stuck', 'browsed']);

const COMPANY_SEED = [
  { slug: 'amazon', name: 'Amazon', sample: true },
  { slug: 'google', name: 'Google', sample: true },
  { slug: 'meta', name: 'Meta', sample: true },
  { slug: 'microsoft', name: 'Microsoft', sample: true },
  { slug: 'apple', name: 'Apple', sample: true },
  { slug: 'stripe', name: 'Stripe', sample: true },
  { slug: 'netflix', name: 'Netflix', sample: true },
  { slug: 'airbnb', name: 'Airbnb', sample: true }
];

export const QUESTION_FILTERS = Object.freeze({
  timeframe: ['30_days', '90_days', '180_days', 'all'],
  difficulty: ['easy', 'medium', 'hard'],
  topics: ['arrays', 'hash-table', 'strings', 'linked-list', 'graphs', 'trees', 'dp', 'two-pointers', 'sliding-window', 'binary-search', 'design', 'heap', 'sorting', 'stack', 'bfs', 'dfs', 'recursion', 'math', 'topological-sort'],
  search: true,
  sort: ['frequency', 'recency', 'difficulty', 'title']
});

export const QUESTIONS = Object.freeze([
  { slug: 'two-sum', title: 'Two Sum', company: 'amazon', difficulty: 'easy', topics: ['arrays', 'hash-table'], frequency: 94, lastSeenDays: 6, synthetic: true },
  { slug: 'add-two-numbers', title: 'Add Two Numbers', company: 'amazon', difficulty: 'medium', topics: ['linked-list', 'math'], frequency: 81, lastSeenDays: 14, synthetic: true },
  { slug: 'longest-substring', title: 'Longest Substring Without Repeating Characters', company: 'amazon', difficulty: 'medium', topics: ['strings', 'sliding-window'], frequency: 88, lastSeenDays: 9, synthetic: true },
  { slug: 'median-two-arrays', title: 'Median of Two Sorted Arrays', company: 'amazon', difficulty: 'hard', topics: ['arrays', 'binary-search'], frequency: 62, lastSeenDays: 30, synthetic: true },
  { slug: 'lru-cache', title: 'LRU Cache', company: 'amazon', difficulty: 'medium', topics: ['design', 'hash-table', 'linked-list'], frequency: 85, lastSeenDays: 4, synthetic: true },
  { slug: 'number-of-islands', title: 'Number of Islands', company: 'amazon', difficulty: 'medium', topics: ['graphs', 'dfs', 'bfs'], frequency: 79, lastSeenDays: 21, synthetic: true },
  { slug: 'valid-parentheses', title: 'Valid Parentheses', company: 'amazon', difficulty: 'easy', topics: ['strings', 'stack'], frequency: 71, lastSeenDays: 45, synthetic: true },
  { slug: 'merge-intervals', title: 'Merge Intervals', company: 'amazon', difficulty: 'medium', topics: ['arrays', 'sorting'], frequency: 68, lastSeenDays: 60, synthetic: true },
  { slug: 'trapping-rain-water', title: 'Trapping Rain Water', company: 'google', difficulty: 'hard', topics: ['arrays', 'two-pointers', 'dp'], frequency: 74, lastSeenDays: 12, synthetic: true },
  { slug: 'word-ladder', title: 'Word Ladder', company: 'google', difficulty: 'hard', topics: ['graphs', 'bfs'], frequency: 58, lastSeenDays: 40, synthetic: true },
  { slug: 'binary-tree-level-order', title: 'Binary Tree Level Order Traversal', company: 'meta', difficulty: 'medium', topics: ['trees', 'bfs'], frequency: 76, lastSeenDays: 8, synthetic: true },
  { slug: 'clone-graph', title: 'Clone Graph', company: 'meta', difficulty: 'medium', topics: ['graphs', 'dfs'], frequency: 64, lastSeenDays: 50, synthetic: true },
  { slug: 'reverse-linked-list', title: 'Reverse Linked List', company: 'microsoft', difficulty: 'easy', topics: ['linked-list', 'recursion'], frequency: 82, lastSeenDays: 5, synthetic: true },
  { slug: 'atoi', title: 'String to Integer (atoi)', company: 'microsoft', difficulty: 'medium', topics: ['strings'], frequency: 55, lastSeenDays: 90, synthetic: true },
  { slug: 'max-profit', title: 'Best Time to Buy and Sell Stock', company: 'apple', difficulty: 'easy', topics: ['arrays', 'dp'], frequency: 77, lastSeenDays: 10, synthetic: true },
  { slug: 'design-hit-counter', title: 'Design Hit Counter', company: 'apple', difficulty: 'medium', topics: ['design'], frequency: 41, lastSeenDays: 120, synthetic: true },
  { slug: 'min-window-substring', title: 'Minimum Window Substring', company: 'stripe', difficulty: 'hard', topics: ['strings', 'sliding-window'], frequency: 66, lastSeenDays: 18, synthetic: true },
  { slug: 'top-k-frequent', title: 'Top K Frequent Elements', company: 'netflix', difficulty: 'medium', topics: ['arrays', 'heap', 'hash-table'], frequency: 73, lastSeenDays: 25, synthetic: true },
  { slug: 'course-schedule', title: 'Course Schedule', company: 'airbnb', difficulty: 'medium', topics: ['graphs', 'topological-sort'], frequency: 69, lastSeenDays: 33, synthetic: true },
  { slug: 'two-sum-ii', title: 'Two Sum II — Input Array Is Sorted', company: 'amazon', difficulty: 'easy', topics: ['arrays', 'two-pointers'], frequency: 60, lastSeenDays: 100, synthetic: true },
  { slug: 'group-anagrams', title: 'Group Anagrams', company: 'amazon', difficulty: 'medium', topics: ['strings', 'hash-table'], frequency: 75, lastSeenDays: 15, synthetic: true },
  { slug: 'kth-largest', title: 'Kth Largest Element in an Array', company: 'amazon', difficulty: 'medium', topics: ['arrays', 'heap'], frequency: 70, lastSeenDays: 28, synthetic: true }
]);

export const ANCHOR = Object.freeze({
  slug: 'two-sum',
  title: 'Two Sum',
  difficulty: 'easy',
  topics: ['arrays', 'hash-table'],
  statement: 'Given an array of integers and a target value, return the indices of two different elements whose sum equals the target. For this practice version, assume exactly one pair exists and the same element may not be used twice. Indices may be returned in either order.',
  examples: [
    { input: 'nums = [2,7,11,15], target = 9', output: '[0,1]', explanation: '2 + 7 equals 9.' },
    { input: 'nums = [3,2,4], target = 6', output: '[1,2]', explanation: '2 + 4 equals 6.' },
    { input: 'nums = [3,3], target = 6', output: '[0,1]', explanation: 'The values are equal, but they are different positions.' }
  ],
  constraints: [
    '2 <= nums.length <= 10^4',
    '-10^9 <= nums[i] <= 10^9',
    '-10^9 <= target <= 10^9',
    'Exactly one valid pair exists in this synthetic adaptation.'
  ],
  starterCode: {
    python: 'class Solution:\n    def twoSum(self, nums: list[int], target: int) -> list[int]:\n        pass\n',
    javascript: '/**\n * @param {number[]} nums\n * @param {number} target\n * @return {number[]}\n */\nfunction twoSum(nums, target) {\n  \n}\n'
  },
  hints: [
    { level: 1, name: 'Clarify Constraints', marker: 'GM-HINT-L1-41c8', text: 'Before solving, ask: can values repeat? Can the same index be used twice? Are negative values allowed? Is exactly one answer guaranteed, and does index order matter?' },
    { level: 2, name: 'Identify Pattern', marker: 'GM-HINT-L2-9be0', text: 'This is a “look up what you have already seen” problem. While scanning, each number implies a needed partner; the useful pattern is fast membership lookup rather than comparing every pair.' },
    { level: 3, name: 'High-Level Approach', marker: 'GM-HINT-L3-7f2a', text: 'Walk left to right. For each value, compute the complement needed to reach the target. Check whether that complement has already been observed; if yes, return both positions. If not, remember the current value with its position and continue.' },
    { level: 4, name: 'Pseudocode', marker: 'GM-HINT-L4-c530', text: 'create empty map seen\nfor index from 0 to end:\n  complement = target - nums[index]\n  if complement exists in seen:\n    return [seen[complement], index]\n  store nums[index] -> index in seen' },
    { level: 5, name: 'Code Skeleton', marker: 'GM-HINT-L5-26d4', text: 'Python skeleton with intentional TODOs.', code: 'class Solution:\n    def twoSum(self, nums: list[int], target: int) -> list[int]:\n        seen = {}\n        for index, value in enumerate(nums):\n            # TODO: compute the complement\n            # TODO: return positions if the complement was seen\n            # TODO: remember the current value and index\n            pass\n        return []\n' },
    { level: 6, name: 'Full Solution', marker: 'GM-HINT-L6-d817', text: 'A single pass is enough. Time complexity is O(n); auxiliary space is O(n) for the lookup map.', code: 'class Solution:\n    def twoSum(self, nums: list[int], target: int) -> list[int]:\n        seen = {}\n        for index, value in enumerate(nums):\n            complement = target - value\n            if complement in seen:\n                return [seen[complement], index]\n            seen[value] = index\n        return []  # unreachable under the stated guarantee\n' }
  ],
  synthetic: true
});

export const TUTOR_SCRIPTS = Object.freeze({
  socratic: [
    { simulated: true, label: SIMULATED_LABEL, text: 'What information do you wish you could recover instantly after looking at each number?' },
    { simulated: true, label: SIMULATED_LABEL, text: 'If the current value is 7 and the target is 9, which earlier value would complete the pair?' },
    { simulated: true, label: SIMULATED_LABEL, text: 'Can you trade a small amount of memory to avoid revisiting earlier elements?' }
  ],
  eli5: [
    { simulated: true, label: SIMULATED_LABEL, text: 'Imagine writing each number you pass on a sticky note with its position. When a new number needs a partner, check the notes first.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'You do not need to compare every pair; you only need to remember what came before.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'The answer appears the moment the missing partner is already on one of your notes.' }
  ],
  interviewer: [
    { simulated: true, label: SIMULATED_LABEL, text: 'Start by stating the brute-force baseline and its complexity, then explain what repeated work you can eliminate.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'I would expect you to call out the one-pass hash-map invariant before writing code.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'After coding, walk through the duplicate-value example and discuss time and space complexity without prompting.' }
  ],
  code_review: [
    { simulated: true, label: SIMULATED_LABEL, text: 'Check that the map stores indices rather than counts; returning positions is the requirement.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'Look for accidental reuse of the same element. The lookup should only contain earlier positions.' },
    { simulated: true, label: SIMULATED_LABEL, text: 'If your loop is nested, identify the invariant that lets the outer scan happen only once.' }
  ]
});

export const DASHBOARD_SAMPLE = Object.freeze({
  sample: true,
  timePracticedThisWeekMinutes: 214,
  solvedCount: 18,
  attemptedCount: 31,
  weakTopics: ['dynamic-programming', 'graphs', 'sliding-window'],
  streak: { value: 6, optionalDisplay: true, note: 'Present in the production dashboard; concepts may choose whether to emphasize it.' },
  tutorBudget: { text: '30 requests / 25,000 tokens per day on the free tier; BYOK bypasses', sample: true }
});

export const FEATURE_STATUS = Object.freeze({
  landing: 'implemented',
  combinedLoginSignup: 'implemented',
  passwordRecovery: { status: 'implemented', detail: 'security question, 3 steps' },
  companyDirectory: 'implemented',
  questionFilters: 'implemented',
  focusMode: 'implemented',
  plainTextareaEditor: 'implemented',
  notes: 'implemented',
  aiTutor4Modes: 'implemented',
  sixLevelHints: 'implemented',
  sessionStates: 'implemented',
  completionOutcomes: 'implemented',
  timer: 'implemented',
  dashboardAnalytics: 'implemented',
  streak: 'implemented',
  byok: 'implemented',
  admin: 'implemented',
  codeExecution: 'absent',
  gradingMasteryScores: 'absent',
  leaderboardsAchievements: 'absent',
  revisionHistory: 'absent',
  nativeMobileApp: 'absent',
  pricingPlans: 'absent'
});

// Sample counts are derived from QUESTIONS so lists and labels always agree.
export const COMPANIES = Object.freeze(COMPANY_SEED.map((c) => Object.freeze({ ...c, questionCount: QUESTIONS.filter((q) => q.company === c.slug).length })));
