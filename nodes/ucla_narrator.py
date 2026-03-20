"""
UCLANarrator — LLM-powered rewriter for UCLA Daily event segments.

Takes a raw segment_text from any fetcher and rewrites it into something
a person would actually want to read on a lobby screen or hear in a brief.
Adds context, relevance, and human interest to dry event listings.

Model: Qwen2.5-3B-Instruct or Qwen2.5-7B-Instruct (configurable).
Both run locally, no API keys needed.

VRAM pattern (learned the hard way, survival guide section 34/40):
  - Lazy-load model on first use
  - Generate text
  - Unload model + empty VRAM cache after generation
  - This frees GPU for downstream TTS / video nodes

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED via NaN (always rewrite since upstream data changes)
  - Deferred imports inside function body
  - Graceful fallback: returns original text if model fails
"""

import time
import logging

log = logging.getLogger("ucla_daily.narrator")

# -- Qwen lazy loader (same load/unload pattern as DMM's Phi-3 refiner) --------
_qwen_model = None
_qwen_tok = None
_qwen_loaded_id = None  # track which model size is loaded


def _get_qwen(model_id):
    """Lazy-load a Qwen2.5-Instruct model in float16 on CUDA."""
    global _qwen_model, _qwen_tok, _qwen_loaded_id

    # If the requested model is already loaded, reuse it
    if _qwen_model is not None and _qwen_loaded_id == model_id:
        return _qwen_model, _qwen_tok

    # If a different model is loaded, unload it first
    if _qwen_model is not None:
        _unload_qwen()

    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        log.info(f"[UCLANarrator] Loading {model_id}...")
        print(f"[UCLA Daily] Loading {model_id} (first run downloads ~2-14 GB)...")

        _qwen_tok = AutoTokenizer.from_pretrained(model_id)
        _qwen_model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch.float16,
        ).to("cuda").eval()

        _qwen_loaded_id = model_id
        log.info(f"[UCLANarrator] {model_id} loaded on CUDA")
        print(f"[UCLA Daily] {model_id} loaded on CUDA")
    except Exception as exc:
        log.exception(f"[UCLANarrator] Failed to load {model_id}: {exc}")
        print(f"[UCLA Daily] Qwen load failed: {exc}")
        _qwen_model = None
        _qwen_tok = None
        _qwen_loaded_id = None

    return _qwen_model, _qwen_tok


def _unload_qwen():
    """Free VRAM after generation so TTS/video nodes have headroom."""
    global _qwen_model, _qwen_tok, _qwen_loaded_id
    if _qwen_model is None:
        return
    try:
        import torch
        del _qwen_model, _qwen_tok
        _qwen_model = None
        _qwen_tok = None
        _qwen_loaded_id = None
        torch.cuda.empty_cache()
        print("[UCLA Daily] Qwen unloaded from VRAM")
    except Exception as exc:
        log.debug(f"[UCLANarrator] Qwen unload: {exc}")


# -- System prompts per mode ---------------------------------------------------

_SYSTEM_LOBBY = (
    "You are a writer for a UCLA campus information display shown on lobby screens "
    "in a graduate student housing building. Your job is to take raw event listings "
    "and rewrite them as short, interesting summaries that residents would actually "
    "want to read while waiting for the elevator.\n\n"
    "Rules:\n"
    "1. Keep ALL facts — titles, dates, names, locations — EXACTLY as given.\n"
    "2. Add brief context that makes each event interesting: why it matters, "
    "what makes it worth attending, who it's for.\n"
    "3. Keep each event to 1-2 sentences max. The whole segment should be "
    "readable in 15-20 seconds.\n"
    "4. Tone: warm, informative, slightly casual — like a smart friend "
    "telling you what's happening on campus.\n"
    "5. Do NOT add fictional details or editorialize.\n"
    "6. Do NOT use emojis, hashtags, or marketing language.\n"
    "7. Output ONLY the rewritten segment — no preamble, no explanation.\n"
)

_SYSTEM_BRIEF = (
    "You are writing a campus news brief for UCLA community members. "
    "Take the raw event data and rewrite it as a concise, informative summary "
    "suitable for a morning briefing email or audio report.\n\n"
    "Rules:\n"
    "1. Preserve ALL facts exactly as given.\n"
    "2. Write in smooth, professional prose — no bullet points.\n"
    "3. Add context and relevance where obvious.\n"
    "4. Keep the total output under 100 words.\n"
    "5. Output ONLY the rewritten text — no preamble.\n"
)

_SYSTEM_MAP = {
    "lobby_card": _SYSTEM_LOBBY,
    "morning_brief": _SYSTEM_BRIEF,
}

# Catch bad LLM outputs
_BAD_OUTPUTS = ["i cannot", "i can't", "i'm sorry", "i apologize", "as an ai",
                "here is", "here's the", "sure,", "certainly", "of course"]


# -- ComfyUI Node -------------------------------------------------------------

class UCLANarrator:
    """LLM-powered rewriter that spices up raw event segments.

    Takes a segment_text STRING from any fetcher and rewrites it
    using Qwen2.5 for context, relevance, and human interest.
    Model is lazy-loaded and unloaded after each run to free VRAM.
    Falls back to original text if Qwen is unavailable.
    """

    CATEGORY = "UCLA Daily"
    FUNCTION = "narrate"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("narrated_text",)
    OUTPUT_NODE = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "segment_text": ("STRING", {
                    "forceInput": True,
                    "tooltip": "Raw segment text from any fetcher node's segment_text output."
                }),
            },
            "optional": {
                "mode": (["lobby_card", "morning_brief", "passthrough"], {
                    "default": "lobby_card",
                    "tooltip": "lobby_card: punchy on-screen summaries. morning_brief: prose for email/audio. passthrough: return unchanged."
                }),
                "model_size": (["Qwen2.5-3B-Instruct", "Qwen2.5-7B-Instruct"], {
                    "default": "Qwen2.5-3B-Instruct",
                    "tooltip": "3B: ~6GB VRAM, faster. 7B: ~14GB VRAM, better quality."
                }),
                "unload_after": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Free VRAM after generation. Disable if chaining multiple narrator nodes."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("NaN")

    def narrate(self, segment_text, mode="lobby_card", model_size="Qwen2.5-3B-Instruct", unload_after=True):
        if not segment_text or not segment_text.strip():
            return ("",)

        if mode == "passthrough":
            return (segment_text,)

        # Map model_size to HuggingFace model ID
        model_map = {
            "Qwen2.5-3B-Instruct": "Qwen/Qwen2.5-3B-Instruct",
            "Qwen2.5-7B-Instruct": "Qwen/Qwen2.5-7B-Instruct",
        }
        model_id = model_map.get(model_size, "Qwen/Qwen2.5-3B-Instruct")

        t0 = time.time()
        model, tok = _get_qwen(model_id)

        if model is None:
            print("[UCLA Daily] Qwen unavailable — returning original text")
            return (segment_text,)

        # Build the prompt
        system_prompt = _SYSTEM_MAP.get(mode, _SYSTEM_LOBBY)
        user_msg = f"Here is the raw event segment to rewrite:\n\n{segment_text}"

        result = self._generate(model, tok, system_prompt, user_msg)

        if unload_after:
            _unload_qwen()

        if not result:
            print("[UCLA Daily] Qwen output rejected — returning original")
            return (segment_text,)

        elapsed = time.time() - t0
        print(f"[UCLA Daily] Narrator ({mode}): {len(segment_text.split())} -> {len(result.split())} words in {elapsed:.1f}s")

        return (result,)

    def _generate(self, model, tok, system_prompt, user_msg):
        """Run Qwen generation. Returns empty string on failure."""
        import torch

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ]

        text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tok(text, return_tensors="pt", truncation=True, max_length=1024).to(model.device)

        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=300,
                temperature=0.7,
                do_sample=True,
                top_p=0.9,
                pad_token_id=tok.eos_token_id,
            )

        new_tokens = out[0][inputs["input_ids"].shape[1]:]
        result = tok.decode(new_tokens, skip_special_tokens=True).strip()

        # Strip wrapping quotes
        if result.startswith('"') and result.endswith('"'):
            result = result[1:-1].strip()

        # Validate
        if len(result.split()) < 5:
            return ""
        if any(b in result.lower()[:60] for b in _BAD_OUTPUTS):
            return ""

        return result
