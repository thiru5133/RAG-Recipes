// Generic retrieval settings and localStorage persistence

export const defaultRetrievalSettings = {
  strategy: 'Structured',
  searchMode: 'Hybrid',
  topK: 5,
  dietaryTag: '',
  reranking: true,
  generateAnswer: true,
}

export const generalRecipePrompts = [
  'What recipes and dishes are in my indexed library?',
  'List the key ingredients and measurements for a dish.',
  'Provide step-by-step cooking instructions.',
  'Are there any dietary substitutions or chef tips mentioned?',
]

export const sampleRecipeQuestions = [
  'How much heavy cream does the paneer butter masala need?',
  'How many grams of green curry paste are in the vegan green curry?',
  'How many calories per serving does the margherita pizza have?',
  'How many grams of dried chickpeas does chana masala use?',
  'What temperature and time for baking the margherita pizza?',
  'What substitutes are suggested for fish sauce in Thai green curry?',
]

const CHATS_STORAGE_KEY = 'mise:recentChats'
const MESSAGES_STORAGE_KEY = 'mise:chatMessages'

export function getStoredRecentChats() {
  try {
    const raw = localStorage.getItem(CHATS_STORAGE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export function saveStoredRecentChats(chats) {
  try {
    localStorage.setItem(CHATS_STORAGE_KEY, JSON.stringify(chats.slice(0, 15)))
  } catch {
    // Ignore storage quota errors
  }
}

export function getStoredMessages() {
  try {
    const raw = localStorage.getItem(MESSAGES_STORAGE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export function saveStoredMessages(messages) {
  try {
    localStorage.setItem(MESSAGES_STORAGE_KEY, JSON.stringify(messages))
  } catch {
    // Ignore storage quota errors
  }
}
