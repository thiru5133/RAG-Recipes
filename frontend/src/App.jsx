import { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar'
import ChatView from './components/ChatView'
import LibraryView from './components/LibraryView'
import RetrievalDrawer from './components/RetrievalDrawer'
import InspectionView from './components/InspectionView'
import AgentsTracesView from './components/AgentsTracesView'
import LoginPage from './components/LoginPage'
import {
  defaultRetrievalSettings,
  getStoredRecentChats,
  saveStoredRecentChats,
  getStoredMessages,
  saveStoredMessages,
} from './data/config'
import { assistantApi } from './api/assistantApi'

const STORAGE_KEY = 'mise:userName'

export default function App() {
  const [userName, setUserName] = useState(() => localStorage.getItem(STORAGE_KEY) || '')
  const [view, setView] = useState('chat')
  const [messages, setMessages] = useState(() => getStoredMessages())
  const [recentChats, setRecentChats] = useState(() => getStoredRecentChats())
  const [recipes, setRecipes] = useState([])
  const [isLoadingRecipes, setIsLoadingRecipes] = useState(false)
  const [chatPrefill, setChatPrefill] = useState('')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [settings, setSettings] = useState(defaultRetrievalSettings)
  const [isQuerying, setIsQuerying] = useState(false)
  const [backendStatus, setBackendStatus] = useState('checking') // 'checking' | 'online' | 'offline'

  // Load recipes dynamically from backend/PDF and check backend health on mount
  useEffect(() => {
    let mounted = true

    // Check backend health
    assistantApi
      .checkHealth()
      .then(() => {
        if (mounted) setBackendStatus('online')
      })
      .catch(() => {
        if (mounted) setBackendStatus('offline')
      })

    // Dynamically load recipes from the PDF compendium
    setIsLoadingRecipes(true)
    assistantApi
      .getRecipes()
      .then((data) => {
        if (mounted) {
          setRecipes(data)
          setIsLoadingRecipes(false)
        }
      })
      .catch((err) => {
        console.error('Failed to load recipes:', err)
        if (mounted) setIsLoadingRecipes(false)
      })

    return () => {
      mounted = false
    }
  }, [])

  // Persist messages when updated
  useEffect(() => {
    saveStoredMessages(messages)
  }, [messages])

  // Persist recent chats when updated
  useEffect(() => {
    saveStoredRecentChats(recentChats)
  }, [recentChats])

  const handleLogin = (name) => {
    localStorage.setItem(STORAGE_KEY, name)
    setUserName(name)
  }

  const handleLogout = () => {
    localStorage.removeItem(STORAGE_KEY)
    setUserName('')
    setMessages([])
    setView('chat')
  }

  const handleNewConversation = () => {
    setMessages([])
    setChatPrefill('')
    setView('chat')
  }

  const handleSelectRecent = (chatText) => {
    setView('chat')
    setChatPrefill(chatText)
  }

  const handleSelectRecipeForChat = (queryPrompt) => {
    setView('chat')
    setChatPrefill(queryPrompt)
  }

  if (!userName) {
    return <LoginPage onSubmit={handleLogin} />
  }

  const handleSendMessage = async (text) => {
    const userMsg = { id: `u-${Date.now()}`, role: 'user', text }
    const loadingBotId = `b-${Date.now()}`
    const placeholderBotMsg = {
      id: loadingBotId,
      role: 'bot',
      loading: true,
      text: '',
      sources: [],
      chips: [],
    }

    setMessages((prev) => [...prev, userMsg, placeholderBotMsg])
    setChatPrefill('')
    setIsQuerying(true)

    // Dynamically update recent chats list
    setRecentChats((prev) => {
      const filtered = prev.filter((item) => item.toLowerCase() !== text.toLowerCase())
      return [text, ...filtered].slice(0, 15)
    })

    try {
      const response = await assistantApi.ask({
        question: text,
        strategy: settings.strategy,
        searchMode: settings.searchMode,
        topK: settings.topK,
        dietaryTag: settings.dietaryTag,
        reranking: settings.reranking,
        generateAnswer: settings.generateAnswer,
      })

      let displayText = response.answer
      const hasError = Boolean(response.error && !response.refused)
      if (response.refused) {
        displayText = response.answer || response.refusalReason || 'The request was declined by guardrails.'
      } else if (hasError) {
        displayText = response.error
      } else if (!response.generated) {
        displayText = `Retrieved ${response.retrievedChunks.length} supporting passages for your query.`
      }

      const completedBotMsg = {
        id: loadingBotId,
        role: 'bot',
        loading: false,
        error: hasError,
        text: displayText || 'No answer generated.',
        refused: response.refused,
        refusedBy: response.refusedBy,
        isEvidenceOnly: !response.generated,
        traceId: response.traceId,
        model: response.model,
        routeReason: response.route?.reason || null,
        totalMs: response.totalMs,
        totalCostUsd: response.totalCostUsd,
        chips: response.chips || [],
        sources: response.sources || [],
      }

      setMessages((prev) =>
        prev.map((msg) => (msg.id === loadingBotId ? completedBotMsg : msg))
      )
    } catch (err) {
      const errorBotMsg = {
        id: loadingBotId,
        role: 'bot',
        loading: false,
        error: true,
        text: err.message || 'Unable to connect to the recipe service. Please ensure the backend is running.',
        sources: [],
        chips: [],
      }

      setMessages((prev) =>
        prev.map((msg) => (msg.id === loadingBotId ? errorBotMsg : msg))
      )
    } finally {
      setIsQuerying(false)
    }
  }

  return (
    <div className="flex h-screen overflow-hidden bg-bg text-text">
      <Sidebar
        activeView={view}
        onNavigate={setView}
        onOpenDrawer={() => setDrawerOpen(true)}
        userName={userName}
        onLogout={handleLogout}
        onNewChat={handleNewConversation}
        backendStatus={backendStatus}
        recentChats={recentChats}
        onSelectRecent={handleSelectRecent}
      />

      <div className="flex-1 flex flex-col min-w-0 relative">
        {view === 'chat' && (
          <ChatView
            messages={messages}
            onSendMessage={handleSendMessage}
            settings={settings}
            onOpenDrawer={() => setDrawerOpen(true)}
            onAttach={() => setView('library')}
            userName={userName}
            isLoading={isQuerying}
            initialInput={chatPrefill}
          />
        )}

        {view === 'library' && (
          <LibraryView
            recipes={recipes}
            isLoadingRecipes={isLoadingRecipes}
            onSelectRecipeForChat={handleSelectRecipeForChat}
            onUpload={() => {}}
          />
        )}

        {view === 'system' && <InspectionView settings={settings} />}

        {view === 'workbench' && <AgentsTracesView />}

        <RetrievalDrawer
          open={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          settings={settings}
          onChange={setSettings}
        />
      </div>
    </div>
  )
}
