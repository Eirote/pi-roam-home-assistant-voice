"""One Assist turn per Pi Roam submission. History belongs to the bound session."""

from __future__ import annotations

import asyncio

from homeassistant.components import conversation
from homeassistant.const import MATCH_ALL
from homeassistant.helpers import intent

from .api import PiRoamConnectionError
from .const import DOMAIN
from .entity import pi_roam_device_info
from .speech import clean_speech, keep_listening


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PiRoamAgent(entry, hass.data[DOMAIN][entry.entry_id])])


class PiRoamAgent(
    conversation.ConversationEntity, conversation.AbstractConversationAgent
):
    """Non-streaming agent; never replay a failed request or expose backend errors."""

    def __init__(self, entry, runtime):
        self.entry = entry
        self.client = runtime["client"]
        self.activity = runtime["conversation_activity"]
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.title
        self._attr_device_info = pi_roam_device_info(entry)

    @property
    def supported_languages(self):
        return MATCH_ALL

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        conversation.async_set_agent(self.hass, self.entry, self)

    async def async_will_remove_from_hass(self):
        conversation.async_unset_agent(self.hass, self.entry)
        await super().async_will_remove_from_hass()

    async def _async_handle_message(self, user_input, chat_log):
        response = intent.IntentResponse(language=user_input.language)
        request = self.activity.start()
        outcome = "failed"
        category = None
        follow = False
        try:
            if request is None:
                raise PiRoamConnectionError("unreachable")
            speech = clean_speech(
                await self.client.async_ask(user_input.text, request.request_id)
            )
            if not speech:
                raise PiRoamConnectionError("malformed")
            chat_log.async_add_assistant_content_without_tools(
                conversation.AssistantContent(agent_id=self.entity_id, content=speech)
            )
            response.async_set_speech(speech)
            follow = keep_listening(self.entry.options.get("follow_up", "auto"), speech)
            outcome = "completed"
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except PiRoamConnectionError as err:
            category = err.error_category
            german = user_input.language.startswith("de")
            if category == "busy":
                message = "Pi ist noch beschäftigt." if german else "Pi is still busy."
            else:
                message = (
                    "Ich habe keine Antwort von Pi erhalten."
                    if german
                    else "I did not receive an answer from Pi."
                )
            response.async_set_error(intent.IntentResponseErrorCode.UNKNOWN, message)
        finally:
            self.activity.finish(request, outcome, error_category=category)
        return conversation.ConversationResult(
            response=response,
            conversation_id=chat_log.conversation_id,
            continue_conversation=follow,
        )
