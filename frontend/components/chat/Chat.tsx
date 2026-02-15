"use client";

import { ChatKit, useChatKit } from "@openai/chatkit-react";
import { authClient } from "@/lib/auth-client";
import { useEffect, useState, useCallback, useRef } from "react";

const CHAT_API_URL = "http://localhost:8001/chatkit";
const CHAT_DOMAIN_KEY = "domain_pk_local_dev";
const CHATKIT_CDN_URL =
  "https://cdn.platform.openai.com/deployments/chatkit/chatkit.js";

/**
 * Load the ChatKit web component script once.
 * Returns a promise that resolves when the custom element is defined.
 */
let _loadPromise: Promise<void> | null = null;
function loadChatKitScript(): Promise<void> {
  if (_loadPromise) return _loadPromise;
  _loadPromise = new Promise<void>((resolve) => {
    // Already defined — script was loaded before
    if (typeof customElements !== "undefined" && customElements.get("openai-chatkit")) {
      resolve();
      return;
    }
    const script = document.createElement("script");
    script.src = CHATKIT_CDN_URL;
    script.async = true;
    script.onload = () => {
      // Wait for the custom element registration
      if (customElements.get("openai-chatkit")) {
        resolve();
      } else {
        customElements.whenDefined("openai-chatkit").then(() => resolve());
      }
    };
    script.onerror = () => {
      _loadPromise = null; // Allow retry
    };
    document.head.appendChild(script);
  });
  return _loadPromise;
}

export default function Chat() {
  const [token, setToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const tokenRef = useRef<string | null>(null);

  const fetchToken = useCallback(async () => {
    try {
      const { data } = await authClient.token();
      if (data?.token) {
        tokenRef.current = data.token;
        setToken(data.token);
        setError(null);
      } else {
        setError("Please log in to use the chat.");
      }
    } catch {
      setError("Unable to authenticate. Please refresh and try again.");
    }
  }, []);

  useEffect(() => {
    fetchToken();
    loadChatKitScript().then(() => setReady(true));
  }, [fetchToken]);

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full p-4 gap-3">
        <p className="text-sm text-red-500 text-center">{error}</p>
        <button
          onClick={fetchToken}
          className="text-sm px-3 py-1.5 rounded-md bg-violet-500 text-white hover:bg-violet-600 transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!token || !ready) {
    return (
      <div className="flex items-center justify-center h-full p-4 text-sm text-muted-foreground">
        Loading chat...
      </div>
    );
  }

  return <ChatPanel tokenRef={tokenRef} />;
}

function ChatPanel({
  tokenRef,
}: {
  tokenRef: React.RefObject<string | null>;
}) {
  const chatkit = useChatKit({
    api: {
      url: CHAT_API_URL,
      domainKey: CHAT_DOMAIN_KEY,
      fetch: async (url, init) => {
        // Refresh JWT before each request
        try {
          const { data } = await authClient.token();
          if (data?.token) {
            tokenRef.current = data.token;
          }
        } catch {
          // Use existing token if refresh fails
        }
        const headers = new Headers(init?.headers);
        const currentToken = tokenRef.current;
        if (currentToken) {
          headers.set("Authorization", `Bearer ${currentToken}`);
        }
        return fetch(url, { ...init, headers });
      },
    },
    composer: {
      attachments: { enabled: false },
    },
  });

  return (
    <div className="h-full w-full">
      <ChatKit control={chatkit.control} className="block h-full w-full" />
    </div>
  );
}
