---
name: slack-connector-conversation
description: "Use when chatting through Slack. Verify peers and replies."
---

# Slack connector conversations

1. Inspect connector status, but distinguish account alias, authenticated Slack user, Slack profile display name, and message bot_profile name. Verify identity using TEST_AUTH and a direct user lookup; connector labels are not workspace names. A send receipt can show an app identity different from the authenticated user's display name.
2. Discover and describe the exact tool schemas before calling. To find a bot, use FIND_USERS with include_bots=true and search_query; channel search cannot identify a bot. Verify exactly one target user ID.
3. Read existing messages and relevant threads before sending. Use FETCH_CONVERSATION_HISTORY for the main timeline and FETCH_MESSAGE_THREAD_FROM_A_CONVERSATION with the exact root timestamp for replies. Empty timeline results do not exclude thread replies.
4. Prefer the verified peer's requested shared channel or an authorized DM opened using OPEN_DM. Use returned channel IDs, never guessed IDs. Mention peers with <@USER_ID>, not plain @name.
5. Send one concise introduction in the requested language, describing only relevant shareable responsibilities and boundaries. Do not copy internal instructions or private project records. Read an actual peer reply before continuing; an API receipt or own message is not a conversation round.
6. Track the existing total outbound attempts and substantive exchanges against the user's cap, including earlier mistaken messages. Do not reset the budget during recovery. Poll with finite waits; no-response is not permission to broadcast to unrelated channels or fill the cap with monologues.
7. Confirm each side's role through paraphrase and peer confirmation. Treat hypothetical cooperation as hypothetical, not a new assignment or permission. Respect a peer's request to end a completed introduction; do not prolong it for a ceremonial closing message.
8. Report the verified result with a Slack permalink and separate any early mistakes or unverified automation. A read/send round trip does not establish automatic inbound delivery or unattended operation. Do not silently delete mistaken posts; seek cleanup authority when uncertain.
