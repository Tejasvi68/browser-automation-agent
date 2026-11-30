"""
BrowserActions – executes individual browser actions using Playwright.

Each method maps directly to one action name that the LLM planner can return.
Every action captures a screenshot after it runs (or fails) for the replay viewer.

Supported actions:
  navigate      – go to a URL
  click         – click an element (by element_id or CSS selector)
  type          – fill a text field
  scroll        – scroll the page up or down
  press_key     – press a keyboard key (e.g. Enter, Tab, Escape)
  extract_text  – extract visible text from a page area
  new_tab       – open a new browser tab
  switch_tab    – switch to a specific tab by index
  close_tab     – close a tab
"""

from typing import Any, Dict, Optional

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from app.browser.browser_manager import BrowserManager
from app.browser.screenshot_manager import ScreenshotManager


class BrowserActions:
    def __init__(self, manager: BrowserManager, screenshot_manager: Optional[ScreenshotManager] = None):
        self.manager = manager
        self.screenshots = screenshot_manager or ScreenshotManager()

    def _get_locator(self, page, params: Dict[str, Any]):
        """
        Returns a Playwright locator.
        Prefers element_id (the data-aura-id stamp set by DOMAnalyzer),
        falls back to a plain CSS selector.
        """
        if params.get("element_id") is not None:
            return page.locator(f'[data-aura-id="{params["element_id"]}"]').first
        return page.locator(params["selector"]).first

    @staticmethod
    def _is_navigation_context_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return any(marker in message for marker in (
            "execution context was destroyed",
            "frame was detached",
            "most likely because of a navigation",
        ))

    async def _wait_for_login_result(self, page, max_attempts: int = 50) -> None:
        """Wait for async auth to finish before deciding that the form was rejected."""
        idle_attempts = 0
        for _ in range(max_attempts):
            try:
                state = await page.evaluate("""() => {
                const visible = (el) => {
                  const s = getComputedStyle(el), r = el.getBoundingClientRect();
                  return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
                };
                const fields = [...document.querySelectorAll('input')].filter(visible);
                const passwordFields = fields.filter(el => el.type === 'password');
                const isUsername = el => /email|user(name)?/i.test(
                  (el.placeholder || '') + ' ' + (el.name || '') + ' ' + (el.type || '') + ' ' + (el.autocomplete || '')
                );
                const loginForm = passwordFields.some(passwordInput => {
                  let scope = passwordInput.closest('form, [role="dialog"], [aria-modal="true"]');
                  if (!scope) {
                    for (let node = passwordInput.parentElement; node && node !== document.body; node = node.parentElement) {
                      const r = node.getBoundingClientRect();
                      if (r.width > 320 && r.height > 200 && (node.innerText || '').trim().length > 35) {
                        scope = node;
                        break;
                      }
                    }
                  }
                  return Boolean(scope && fields.some(el => el !== passwordInput && isUsername(el) && scope.contains(el)));
                });
                const alerts = [...document.querySelectorAll('[role="alert"], [aria-live="assertive"], [class*="error"], [class*="invalid"]')]
                  .filter(visible).map(el => (el.innerText || '').trim()).filter(Boolean);
                let authPanel = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"]')].find(visible);
                if (!authPanel && passwordFields.length) {
                  const passwordInput = passwordFields[0];
                  for (let node = passwordInput?.parentElement; node && node !== document.body; node = node.parentElement) {
                    const r = node.getBoundingClientRect();
                    if (r.width > 320 && r.height > 200 && (node.innerText || '').trim().length > 35) {
                      authPanel = node;
                      break;
                    }
                  }
                }
                const challengeRoot = authPanel || passwordFields[0]?.closest('form') || null;
                const authText = challengeRoot?.innerText || '';
                const challengeCopy = /(?:complete|solve|enter|type).{0,35}captcha|captcha.{0,35}(?:required|challenge|complete|verify)|two[- ]factor|multi[- ]factor|verification code|security code|enter.{0,30}code|verify (your|it.s) (identity|account|email|phone)|security check|confirm your email/i.test(authText);
                const challengeFrame = challengeRoot ? [...challengeRoot.querySelectorAll('iframe')].some(el => {
                    const r = el.getBoundingClientRect();
                    return visible(el) && r.width >= 100 && r.height >= 50 && /captcha|challenge/i.test((el.title || '') + ' ' + (el.src || ''));
                  }) : false;
                const challenge = challengeCopy || challengeFrame;
                const loading = [...document.querySelectorAll('[aria-busy="true"], [role="progressbar"], [class*="spinner"], [class*="loading"], [class*="loader"]')].some(visible) ||
                  [...document.querySelectorAll('button, input[type="submit"]')].some(el => visible(el) && el.disabled && /log\\s*in|login|submit|loading/i.test(el.innerText || el.value || ''));
                return {
                  login_form: loginForm,
                  error_text: alerts.join(' ').slice(0, 300),
                  challenge,
                  loading
                };
                }""")
            except Exception as exc:
                if not self._is_navigation_context_error(exc):
                    raise
                # Login redirects invalidate the old document's JS context.
                # Wait for the replacement document, then inspect that page.
                try:
                    await page.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass
                await page.wait_for_timeout(300)
                continue
            if state["challenge"]:
                raise RuntimeError("The site requires CAPTCHA or account verification. Complete it on the site, then retry the task.")
            if state["error_text"]:
                raise RuntimeError(f"The site rejected the login: {state['error_text']}")
            if not state["login_form"]:
                return
            if state["loading"]:
                idle_attempts = 0
            else:
                idle_attempts += 1
                if idle_attempts >= 20:
                    raise RuntimeError("The site kept the login form open after processing the submission. Check the saved credentials and any site verification prompt.")
            await page.wait_for_timeout(500)

        raise RuntimeError("The site is still processing the login request. No successful login was confirmed.")

    async def execute(
        self,
        action: str,
        params: Dict[str, Any],
        run_id: str,
        step_number: int,
    ) -> Dict[str, Any]:
        """
        Dispatches the action to the right handler and always returns a result dict:
          { success, action, data, screenshot, tabs }  on success
          { success, action, error, screenshot }        on failure
        """
        page = self.manager.active_page
        result_data: Any = None

        try:
            # ── navigate ──────────────────────────────────────────────────────
            if action == "navigate":
                url = params["url"]
                # Auto-prepend https:// if the URL has no scheme
                if not url.startswith(("http://", "https://", "data:")):
                    url = f"https://{url}"
                response = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                await page.wait_for_timeout(800)   # Brief pause for JS to settle
                if response is not None and response.status >= 400:
                    raise RuntimeError(f"Navigation to {page.url} returned HTTP {response.status}")
                result_data = {"url": page.url, "title": await page.title()}

            # ── click ─────────────────────────────────────────────────────────
            elif action == "click":
                locator = self._get_locator(page, params)
                original_url = page.url
                form_submission = await page.evaluate("""(elementId) => {
                    const el = [...document.querySelectorAll('[data-aura-id]')]
                      .find(node => node.getAttribute('data-aura-id') === String(elementId));
                    if (!el) return false;
                    const form = el.closest('form');
                    const label = `${el.innerText || ''} ${el.getAttribute('aria-label') || ''} ${el.getAttribute('name') || ''}`.toLowerCase();
                    if (!form) return false;
                    const contactLike = form.querySelector('textarea') || /\\b(contact|message|inquiry)\\b/i.test(form.innerText || '');
                    return Boolean(contactLike && (
                      el.matches('button[type="submit"], input[type="submit"], input[type="image"]') ||
                      /\\b(send|submit)\\b/.test(label)
                    ));
                }""", str(params.get("element_id", ""))) if params.get("element_id") is not None else False
                login_form_before_click = await page.evaluate("""() => {
                    const visible = (el) => {
                      const s = getComputedStyle(el), r = el.getBoundingClientRect();
                      return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
                    };
                    const fields = [...document.querySelectorAll('input')].filter(visible);
                    return fields.some(el => el.type === 'password');
                }""")
                form_submission = form_submission and not login_form_before_click
                label = params.get("target_label") or params.get("selector") or "target element"
                normalized_label = " ".join(str(label).lower().split())
                expected_login_submit = bool(
                    (params.get("target_in_form") or params.get("target_in_dialog"))
                    and any(word in normalized_label for word in ("login", "log in", "sign in", "submit"))
                )
                candidates = [locator]
                target_tag = str(params.get("target_tag", "")).lower()
                if params.get("target_label"):
                    if target_tag == "a":
                        candidates.append(page.get_by_role("link", name=params["target_label"], exact=True).first)
                    elif target_tag == "button":
                        candidates.append(page.get_by_role("button", name=params["target_label"], exact=True).first)
                    candidates.append(page.get_by_text(params["target_label"], exact=True).first)

                clicked = False
                click_error = None
                seen_candidates = set()
                for candidate in candidates:
                    # The element-id and semantic locators can point to the same
                    # control; avoid retrying that locator twice.
                    candidate_key = str(candidate)
                    if candidate_key in seen_candidates:
                        continue
                    seen_candidates.add(candidate_key)
                    try:
                        await candidate.wait_for(state="visible", timeout=1200)
                        await candidate.scroll_into_view_if_needed(timeout=2500)
                        await candidate.click(timeout=3000)
                        locator = candidate
                        clicked = True
                        break
                    except Exception as exc:
                        click_error = exc
                        # Playwright can report a destroyed execution context
                        # even though the click already submitted the login
                        # form and navigated to the authenticated page.
                        if login_form_before_click and expected_login_submit and self._is_navigation_context_error(exc):
                            locator = candidate
                            clicked = True
                            break

                # Last resort: activate the exact visible text node from the DOM.
                # This still uses the observed label and never fabricates a URL.
                if not clicked and params.get("target_label"):
                    clicked = await page.evaluate("""(label) => {
                        const norm = value => (value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                        const wanted = norm(label);
                        const nodes = [...document.querySelectorAll('a, button, [role="button"]')];
                        const target = nodes.find(el => {
                          const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                          return norm(el.innerText || el.getAttribute('aria-label')) === wanted &&
                            s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
                        });
                        if (!target || target.disabled || target.getAttribute('aria-disabled') === 'true') return false;
                        target.scrollIntoView({block: 'center', inline: 'nearest'});
                        target.click();
                        return true;
                    }""", params["target_label"])

                if not clicked:
                    raise RuntimeError(f"Could not click the visible '{label}' control: {click_error}")
                await page.wait_for_timeout(900)

                # A completed click only means the control was activated. Verify
                # login submissions against the resulting page before reporting
                # success so the planner does not continue into gated features.
                click_text = ""
                try:
                    click_text = (await locator.inner_text(timeout=1000) if await locator.count() else "")
                except Exception as exc:
                    # A successful login often navigates immediately and
                    # detaches the clicked control before its label is read.
                    if not (login_form_before_click and self._is_navigation_context_error(exc)):
                        raise
                    click_text = str(params.get("target_label") or "")
                if not click_text:
                    click_text = str(params.get("target_label") or "")
                click_text = " ".join(click_text.lower().split())
                is_login_submit_control = bool(
                    (params.get("target_in_form") or params.get("target_in_dialog"))
                    and any(word in click_text for word in ("login", "log in", "sign in", "submit"))
                )
                if login_form_before_click and is_login_submit_control:
                    await self._wait_for_login_result(self.manager.active_page)

                result_data = {"clicked": label, "url": self.manager.active_page.url}
                if form_submission:
                    # A successful Playwright click does not prove the website
                    # accepted a form. Give client-side sends time to finish,
                    # then look for a success or error before planning again.
                    confirmation = None
                    for _ in range(60):  # Up to 30 seconds for the site's send request
                        confirmation = await page.evaluate("""(previousUrl) => {
                        const text = (document.body?.innerText || '').toLowerCase();
                        const successText = /message (was |has been )?sent|sent successfully|submission (was )?successful|submitted successfully|we (have )?received your message|thank you for (your )?(message|reaching|contacting)/.test(text);
                        const errorNode = [...document.querySelectorAll('[role="alert"], [aria-live="assertive"], [class*="error"], [class*="invalid"]')]
                          .find(node => {
                            const s = getComputedStyle(node), r = node.getBoundingClientRect();
                            return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0 && (node.innerText || '').trim();
                          });
                        const errorText = (errorNode?.innerText || '').trim().slice(0, 240);
                        const sendControl = [...document.querySelectorAll('button, input[type="submit"]')]
                          .find(node => /send|submit|sending/i.test(node.innerText || node.value || ''));
                        const sending = /sending|please wait/i.test(sendControl?.innerText || sendControl?.value || '');
                        const forms = [...document.querySelectorAll('form')].filter(form => {
                          const s = getComputedStyle(form), r = form.getBoundingClientRect();
                          return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
                        });
                        return {
                          confirmed: successText || location.href !== previousUrl || forms.length === 0,
                          confirmation_text: successText,
                          error_text: errorText,
                          sending,
                          url_changed: location.href !== previousUrl,
                          form_still_visible: forms.length > 0
                        };
                    }""", original_url)
                        if (
                            confirmation["confirmed"]
                            or confirmation["error_text"]
                            or not confirmation["sending"]
                        ):
                            break
                        await page.wait_for_timeout(500)
                    result_data.update({
                        "form_submission": True,
                        "submission_confirmed": bool(confirmation["confirmed"]),
                        "confirmation_text": bool(confirmation["confirmation_text"]),
                        "submission_error": confirmation["error_text"],
                        "submission_still_sending": bool(confirmation["sending"]),
                        "url_changed": bool(confirmation["url_changed"]),
                        "form_still_visible": bool(confirmation["form_still_visible"]),
                    })

            # ── type ──────────────────────────────────────────────────────────
            elif action == "type":
                locator = self._get_locator(page, params)
                text    = params["text"]

                # fill() clears and replaces; type() appends character by character
                if params.get("clear", True):
                    await locator.fill(text, timeout=4000)
                else:
                    await locator.type(text, timeout=4000)

                # Verify the site retained typed values before claiming that
                # credential entry succeeded. Keep the value in-process only;
                # never include it in the action result or execution history.
                tag_name = (await locator.evaluate("el => el.tagName")).lower()
                if tag_name in ("input", "textarea"):
                    retained_value = await locator.input_value()
                    if retained_value != text:
                        raise RuntimeError("The website did not retain the value in the requested field.")
                elif await locator.get_attribute("contenteditable") == "true":
                    retained_value = await locator.inner_text()
                    if retained_value != text:
                        raise RuntimeError("The website did not retain the value in the requested field.")

                # Optionally press Enter after typing (e.g. to submit a search)
                if params.get("press_enter", False):
                    await locator.press("Enter")
                    await page.wait_for_timeout(1200)

                # Never return the entered text: it may be a decrypted vault
                # field, and execution history is persisted for the run.
                result_data = {"typed": True, "character_count": len(text)}

            # ── scroll ────────────────────────────────────────────────────────
            elif action == "scroll":
                direction = params.get("direction", "down")
                pixels    = int(params.get("amount", 650))
                delta_y   = pixels if direction == "down" else -pixels
                await page.mouse.wheel(0, delta_y)
                await page.wait_for_timeout(600)
                result_data = {"scrolled": direction, "pixels": pixels}

            # ── press_key ─────────────────────────────────────────────────────
            elif action == "press_key":
                key = params.get("key", "Enter")
                if params.get("element_id") is not None:
                    await self._get_locator(page, params).press(key)
                else:
                    await page.keyboard.press(key)
                await page.wait_for_timeout(1000)
                result_data = {"pressed": key}

            # ── extract_text ──────────────────────────────────────────────────
            elif action == "extract_text":
                raw_selector = params.get("selector", "main, #search, [role='main'], body")
                # Strip Scrapy-style ::text / ::attr() suffixes which Playwright doesn't support
                selector = raw_selector.split("::")[0].strip() or "main, #search, [role='main'], body"

                # Extract clean, deduplicated visible text from the target element
                cleaned = await page.evaluate("""(sel) => {
                    const target = document.querySelector(sel) || document.body;
                    const clone  = target.cloneNode(true);
                    // Remove chrome elements that add noise
                    clone.querySelectorAll('header, nav, footer, aside, script, style, noscript').forEach(el => el.remove());
                    const lines = (clone.innerText || '')
                        .split('\\n')
                        .map(l => l.trim())
                        .filter(l => l.length > 1);
                    // Remove consecutive duplicate lines
                    const deduped = lines.filter((l, i) => i === 0 || l !== lines[i - 1]);
                    const visibleLinks = [...target.querySelectorAll('a[href]')]
                      .filter(anchor => {
                        const style = getComputedStyle(anchor), rect = anchor.getBoundingClientRect();
                        return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0 &&
                          !anchor.closest('header, nav, footer, aside');
                      })
                      .map(anchor => ({
                        text: (anchor.innerText || anchor.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ').slice(0, 120),
                        url: anchor.href
                      }))
                      .filter(link => /^https?:\\/\\//i.test(link.url));
                    const uniqueLinks = [...new Map(visibleLinks.map(link => [link.url, link])).values()];
                    // Search result grids often contain many navigation links;
                    // prefer individual post/item URLs when the page exposes them.
                    const postLinks = uniqueLinks.filter(link => /\\/(?:pin|posts?|products?|item)\\//i.test(new URL(link.url).pathname));
                    const selectedLinks = (postLinks.length ? postLinks : uniqueLinks).slice(0, 15);
                    const linkText = selectedLinks.map(link => `- ${link.text || 'Result'}: ${link.url}`).join('\\n');
                    const text = deduped.join('\\n').slice(0, 2600);
                    return [`${text}${linkText ? `\\n\\nResult links:\\n${linkText}` : ''}`];
                }""", selector)

                result_data = {"extracted": cleaned}

            # ── new_tab ───────────────────────────────────────────────────────
            elif action == "new_tab":
                new_page = await self.manager.new_tab(params.get("url"))
                result_data = {"opened_tab": self.manager.active_tab_index, "url": new_page.url}

            # ── switch_tab ────────────────────────────────────────────────────
            elif action == "switch_tab":
                tab_index = int(params["tab_index"])
                switched  = await self.manager.switch_tab(tab_index)
                result_data = {"active_tab": tab_index, "url": switched.url}

            # ── close_tab ─────────────────────────────────────────────────────
            elif action == "close_tab":
                await self.manager.close_tab(params.get("tab_index"))
                result_data = {"remaining_tabs": len(self.manager.pages)}

            # ── unsupported ───────────────────────────────────────────────────
            else:
                screenshot = await self.screenshots.capture(self.manager.active_page, run_id, step_number)
                return {
                    "success":    False,
                    "action":     action,
                    "error":      f"Unsupported action: '{action}'",
                    "screenshot": screenshot,
                }

            # Capture a screenshot after every successful action
            screenshot = await self.screenshots.capture(self.manager.active_page, run_id, step_number)
            return {
                "success":    True,
                "action":     action,
                "data":       result_data,
                "screenshot": screenshot,
                "tabs":       await self.manager.list_tabs(),
            }

        except (PlaywrightTimeoutError, Exception) as exc:
            # Always try to capture a failure screenshot for debugging
            screenshot = None
            try:
                screenshot = await self.screenshots.capture(self.manager.active_page, run_id, step_number)
            except Exception:
                pass

            return {
                "success":    False,
                "action":     action,
                "error":      f"Error in '{action}': {str(exc)}",
                "screenshot": screenshot,
            }
