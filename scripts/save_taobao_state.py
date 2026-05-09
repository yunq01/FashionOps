from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.core.config_loader import load_store_config

PROJECT_ROOT = BASE_DIR
STATE_DIR = PROJECT_ROOT / "data" / "state"
PROFILE_ROOT = STATE_DIR / "profiles"
STATE_DIR.mkdir(parents=True, exist_ok=True)
PROFILE_ROOT.mkdir(parents=True, exist_ok=True)

USERNAME_INPUT_SELECTOR = "#fm-login-id"
PASSWORD_INPUT_SELECTOR = "#fm-login-password"
LOGIN_BUTTON_SELECTOR = "#login-form > div.fm-btn > button"

# Taobao NC (Net Citizen) slider captcha selectors, ordered by priority.
# The NC widget is served by Alibaba's risk control and uses id suffixes like _n1z.
SLIDER_HANDLER_SELECTORS = [
    "#nc_1_n1z",           # NC v1 – most common on Taobao/Tmall login
    "[id$='_n1z']",        # NC vX generic suffix match
    ".btn_slide",          # fallback class used by some Ali NC variants
    ".slider-handler",     # generic slider handler class
    ".nc_iconfont.btn_slide",
]

# Container selectors used to detect that a slider challenge is present.
SLIDER_CONTAINER_SELECTORS = [
    "#nc_1_wrapper",
    "[id$='_wrapper'].nc-container",
    ".nc-container",
    ".slider-container",
    ".captcha-slider",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Manual login and save Taobao persistent profile/state/cookies.")
    parser.add_argument("--shop-code", default="taobao_shop_a")
    parser.add_argument("--login-url", default="https://myseller.taobao.com/home.htm/QnworkbenchHome/")
    parser.add_argument("--browser-channel", default="chromium", choices=["chromium", "chrome"])
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--slow-mo", type=int, default=200)
    parser.add_argument("--wait-ms", type=int, default=1500)
    parser.add_argument(
        "--proxy-server",
        default=None,
        help="Optional proxy server, e.g. http://127.0.0.1:7890",
    )
    parser.add_argument(
        "--force-direct",
        action="store_true",
        help="Force direct connection (disable proxy).",
    )
    parser.add_argument(
        "--load-existing-state",
        action="store_true",
        help="Import existing state_sycm.json into the persistent profile before opening the page.",
    )
    parser.add_argument(
        "--stealth",
        action="store_true",
        help="Apply playwright-stealth to the page when the package is installed.",
    )
    parser.add_argument(
        "--auto-click-login",
        action="store_true",
        help="Try clicking one visible login button once after opening the page.",
    )
    parser.add_argument(
        "--auto-fill-credentials",
        action="store_true",
        help="Read username/password from stores.yaml by --shop-code, fill and submit login form.",
    )
    parser.add_argument(
        "--auto-relogin",
        action="store_true",
        help="Auto relogin mode: try auto fill+submit, then wait until logged in and auto-save state/cookies.",
    )
    parser.add_argument(
        "--relogin-timeout-seconds",
        type=int,
        default=180,
        help="Max wait time for relogin success in --auto-relogin mode.",
    )
    parser.add_argument(
        "--relogin-check-interval-seconds",
        type=float,
        default=2.0,
        help="Polling interval when waiting relogin success.",
    )
    parser.add_argument(
        "--auto-slide",
        action="store_true",
        help="Automatically attempt slider captcha verification after login form submission.",
    )
    parser.add_argument(
        "--slide-detect-timeout-ms",
        type=int,
        default=5000,
        help="Max time (ms) to wait for slider captcha to appear after form submit.",
    )
    parser.add_argument(
        "--slide-max-retries",
        type=int,
        default=3,
        help="How many times to retry slider verification if the challenge resets.",
    )
    return parser.parse_args()


def resolve_state_file(shop_code: str) -> Path:
    return STATE_DIR / f"{shop_code}_state_sycm.json"


def resolve_cookie_file(shop_code: str) -> Path:
    return STATE_DIR / f"{shop_code}_cookies_sycm.json"


def resolve_profile_dir(shop_code: str) -> Path:
    path = PROFILE_ROOT / shop_code
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_proxy_server(raw: str | None) -> str | None:
    if raw and raw.strip():
        return raw.strip()
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        value = os.getenv(key, "").strip()
        if value:
            return value
    return None


def apply_stealth_if_requested(page, enabled: bool) -> None:
    if not enabled:
        return

    try:
        from playwright_stealth import stealth_sync
    except ImportError:
        stealth_sync = None

    if stealth_sync is not None:
        stealth_sync(page)
        print("stealth=enabled:stealth_sync")
        return

    try:
        from playwright_stealth import Stealth
    except ImportError:
        print("stealth=skipped: playwright_stealth is not installed")
        return

    stealth = Stealth()
    if hasattr(stealth, "apply_stealth_sync"):
        stealth.apply_stealth_sync(page)
        print("stealth=enabled:Stealth.apply_stealth_sync")
        return

    print("stealth=skipped: unsupported playwright_stealth API")


def try_auto_click_login(page, enabled: bool) -> bool:
    if not enabled:
        return False

    candidates = [
        "button:has-text('登录')",
        "button:has-text('立即登录')",
        "[role='button']:has-text('登录')",
        "text=登录",
    ]
    for selector in candidates:
        try:
            target = page.locator(selector).first
            if target.is_visible(timeout=1500):
                target.click(timeout=3000)
                print(f"auto_click_login=clicked selector={selector}")
                return True
        except Exception:
            continue

    print("auto_click_login=not_clicked")
    return False


def resolve_shop_credentials(shop_code: str) -> tuple[str, str] | None:
    for store in load_store_config():
        if store.get("shop_code") != shop_code:
            continue
        username = str(store.get("username") or "").strip()
        password = str(store.get("password") or "").strip()
        if username and password:
            return username, password
        return None
    return None


def is_login_success_url(url: str) -> bool:
    text = (url or "").strip().lower()
    return bool(text) and ("login" not in text)


def iter_login_scopes(page):
    yield "main", page
    for idx, frame in enumerate(page.frames):
        if frame == page.main_frame:
            continue
        yield f"frame[{idx}] {frame.url}", frame


def find_login_scope(page, timeout_ms: int = 12000):
    deadline = time.time() + max(timeout_ms, 500) / 1000.0
    while time.time() < deadline:
        for scope_name, scope in iter_login_scopes(page):
            try:
                username_input = scope.locator(f"{USERNAME_INPUT_SELECTOR}:visible").first
                password_input = scope.locator(f"{PASSWORD_INPUT_SELECTOR}:visible").first
                login_button = scope.locator(f"{LOGIN_BUTTON_SELECTOR}:visible").first
                if (
                    username_input.count() > 0
                    and password_input.count() > 0
                    and login_button.count() > 0
                ):
                    return scope_name, scope
            except Exception:
                continue
        page.wait_for_timeout(400)
    return None, None


def try_auto_fill_and_submit(page, enabled: bool, shop_code: str) -> bool:
    if not enabled:
        return False

    creds = resolve_shop_credentials(shop_code)
    if not creds:
        raise RuntimeError(f"missing username/password in stores.yaml for shop_code={shop_code}")
    username, password = creds

    scope_name, scope = find_login_scope(page, timeout_ms=15000)
    if scope is None:
        frame_urls = [str(frame.url or "").strip() for frame in page.frames]
        title = ""
        try:
            title = page.title()
        except Exception:
            title = ""
        raise RuntimeError(
            "taobao_login_form_not_found "
            f"current_url={page.url} title={title} frame_count={len(page.frames)} frame_urls={frame_urls}"
        )

    username_input = scope.locator(f"{USERNAME_INPUT_SELECTOR}:visible").first
    password_input = scope.locator(f"{PASSWORD_INPUT_SELECTOR}:visible").first
    login_button = scope.locator(f"{LOGIN_BUTTON_SELECTOR}:visible").first
    username_input.wait_for(state="visible", timeout=8000)
    password_input.wait_for(state="visible", timeout=8000)
    username_input.fill(username, timeout=8000)
    password_input.fill(password, timeout=8000)
    login_button.click(timeout=8000)
    print(f"auto_fill_credentials=submitted scope={scope_name}")
    return True


def wait_for_login_success(page, timeout_seconds: int, interval_seconds: float) -> bool:
    deadline = time.time() + max(timeout_seconds, 1)
    while time.time() < deadline:
        try:
            if is_login_success_url(page.url):
                return True
        except Exception:
            pass
        page.wait_for_timeout(max(int(interval_seconds * 1000), 200))
    return False


# ---------------------------------------------------------------------------
# Slider captcha helpers
# ---------------------------------------------------------------------------

def _find_slider_handler(page, timeout_ms: int = 5000):
    """Return (selector, locator) for the first visible slider handler, or (None, None)."""
    deadline = time.time() + max(timeout_ms, 500) / 1000.0
    while time.time() < deadline:
        for sel in SLIDER_HANDLER_SELECTORS:
            try:
                loc = page.locator(sel).first
                if loc.count() > 0 and loc.is_visible(timeout=300):
                    return sel, loc
            except Exception:
                continue
        page.wait_for_timeout(300)
    return None, None


def _is_slider_present(page, timeout_ms: int = 1000) -> bool:
    """Quick check: is any slider container visible right now?"""
    for sel in SLIDER_CONTAINER_SELECTORS:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=timeout_ms):
                return True
        except Exception:
            continue
    return False


def _human_move(page, x0: float, y0: float, x1: float, y1: float, steps: int = 20) -> None:
    """
    Move mouse from (x0, y0) to (x1, y1) with randomised intermediate waypoints
    to mimic human hand movement and avoid bot-detection heuristics.

    Strategy:
    - Divide the total X distance into `steps` increments.
    - Add slight random Y jitter on each step (within ±3 px of the start Y).
    - Inject a small random sleep between steps to vary velocity.
    """
    dx = (x1 - x0) / steps
    for i in range(1, steps + 1):
        cur_x = x0 + dx * i
        # Small vertical jitter – keep within ±3 px of the slider centre.
        jitter_y = y0 + random.uniform(-3, 3)
        page.mouse.move(cur_x, jitter_y)
        # Randomise step delay: fast in the middle, slightly slower at edges.
        if i < 3 or i > steps - 3:
            time.sleep(random.uniform(0.015, 0.040))
        else:
            time.sleep(random.uniform(0.005, 0.018))


def _attempt_slide(page, handler_sel: str) -> bool:
    """
    Perform one slider-drag attempt.  Returns True if the drag completed
    without raising an exception (the challenge may still have failed –
    the caller checks for re-appearance of the slider).
    """
    try:
        handler = page.locator(handler_sel).first
        handler.scroll_into_view_if_needed(timeout=3000)
        box = handler.bounding_box(timeout=3000)
        if not box:
            print(f"slider=bounding_box_none selector={handler_sel}")
            return False

        cx = box["x"] + box["width"] / 2
        cy = box["y"] + box["height"] / 2

        # Determine slide distance: try to reach the right edge of the track.
        # We look for the container to get its width; fall back to 280 px.
        slide_distance = _get_track_width(page, handler_sel) or 280.0

        page.mouse.move(cx, cy)
        page.wait_for_timeout(random.randint(80, 180))
        page.mouse.down()
        page.wait_for_timeout(random.randint(60, 120))

        _human_move(page, cx, cy, cx + slide_distance, cy, steps=random.randint(18, 28))

        # Brief pause at the right end before releasing – mimics human hesitation.
        page.wait_for_timeout(random.randint(80, 200))
        page.mouse.up()

        print(
            f"slider=dragged selector={handler_sel} "
            f"from_x={cx:.1f} distance={slide_distance:.1f}"
        )
        return True
    except Exception as exc:
        print(f"slider=drag_error selector={handler_sel} error={exc}")
        return False


def _get_track_width(page, handler_sel: str) -> float | None:
    """
    Estimate slide track width from the container element.
    Walks up from the handler selector trying known container selectors.
    """
    for container_sel in SLIDER_CONTAINER_SELECTORS:
        try:
            loc = page.locator(container_sel).first
            if loc.count() == 0:
                continue
            box = loc.bounding_box(timeout=1000)
            if box and box["width"] > 50:
                # Subtract the handler's own width so we slide to the right edge.
                handler_box = page.locator(handler_sel).first.bounding_box(timeout=1000)
                handler_width = handler_box["width"] if handler_box else 0
                return box["width"] - handler_width
        except Exception:
            continue
    return None


def try_slide_verification(
    page,
    enabled: bool,
    detect_timeout_ms: int = 5000,
    max_retries: int = 3,
) -> bool:
    """
    Detect and solve Taobao's NC slider captcha.

    Returns True  – slider was found and a drag was performed (may have passed).
    Returns False – slider was not found within detect_timeout_ms (no captcha present).
    Raises RuntimeError – slider found but could not be solved after max_retries.
    """
    if not enabled:
        return False

    handler_sel, _ = _find_slider_handler(page, timeout_ms=detect_timeout_ms)
    if handler_sel is None:
        print("slider=not_detected")
        return False

    print(f"slider=detected selector={handler_sel} max_retries={max_retries}")

    for attempt in range(1, max_retries + 1):
        success = _attempt_slide(page, handler_sel)
        if not success:
            print(f"slider=attempt_failed attempt={attempt}/{max_retries}")
            page.wait_for_timeout(800)
            continue

        # Give the page time to validate the drag result.
        page.wait_for_timeout(1200)

        # If the slider is gone, the challenge passed.
        if not _is_slider_present(page, timeout_ms=1500):
            print(f"slider=passed attempt={attempt}")
            return True

        print(f"slider=challenge_reset attempt={attempt}/{max_retries}")
        # Small back-off before the next retry.
        page.wait_for_timeout(random.randint(600, 1200))

    raise RuntimeError(
        f"slider_verification_failed after {max_retries} attempts "
        f"selector={handler_sel} current_url={page.url}"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()
    if args.auto_relogin or args.auto_fill_credentials:
        args.stealth = True
    shop_code = args.shop_code.strip()
    state_file = resolve_state_file(shop_code)
    cookie_file = resolve_cookie_file(shop_code)
    profile_dir = resolve_profile_dir(shop_code)
    proxy_server = resolve_proxy_server(args.proxy_server)

    with sync_playwright() as p:
        base_launch_kwargs: dict = {
            "user_data_dir": str(profile_dir),
            "headless": args.headless,
            "slow_mo": args.slow_mo,
            "ignore_https_errors": True,
        }
        browser_args: list[str] = []
        if proxy_server:
            base_launch_kwargs["proxy"] = {"server": proxy_server}
            print(f"proxy_server={proxy_server}")
        if args.force_direct:
            browser_args.extend(["--no-proxy-server", "--proxy-server=direct://", "--proxy-bypass-list=*"])
            print("force_direct=true")
        if browser_args:
            base_launch_kwargs["args"] = browser_args

        launch_channel = args.browser_channel
        print(f"launch_channel={launch_channel}")
        launch_kwargs = dict(base_launch_kwargs)
        if launch_channel == "chrome":
            launch_kwargs["channel"] = "chrome"
        try:
            context = p.chromium.launch_persistent_context(**launch_kwargs)
        except PlaywrightError as exc:
            if launch_channel != "chrome":
                print(f"warning=launch_failed channel={launch_channel} error={exc}")
                print("warning=retry_launch_with_channel=chrome")
                fallback_kwargs = dict(base_launch_kwargs)
                fallback_kwargs["channel"] = "chrome"
                context = p.chromium.launch_persistent_context(**fallback_kwargs)
                print("launch_channel=chrome")
            else:
                raise
        if args.load_existing_state and state_file.exists():
            imported = json.loads(state_file.read_text(encoding="utf-8"))
            cookies = imported.get("cookies") if isinstance(imported, dict) else None
            if cookies:
                context.add_cookies(cookies)
                print(f"imported_state_cookie_count={len(cookies)}")
            else:
                print("imported_state_cookie_count=0")

        page = context.pages[0] if context.pages else context.new_page()
        apply_stealth_if_requested(page, args.stealth)
        print(f"profile_dir={profile_dir}")
        print(f"state_file={state_file}")
        print(f"cookie_file={cookie_file}")
        page.goto(args.login_url, wait_until="domcontentloaded")
        page.wait_for_timeout(args.wait_ms)

        auto_mode = args.auto_relogin
        if auto_mode:
            if is_login_success_url(page.url):
                print("auto_relogin=already_logged_in")
            else:
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    pass
                try_auto_fill_and_submit(page, True, shop_code)

                # Attempt slider captcha immediately after form submission.
                try_slide_verification(
                    page,
                    enabled=args.auto_slide,
                    detect_timeout_ms=args.slide_detect_timeout_ms,
                    max_retries=args.slide_max_retries,
                )

                print("auto_relogin=waiting_for_login_success")
                if not wait_for_login_success(page, args.relogin_timeout_seconds, args.relogin_check_interval_seconds):
                    raise SystemExit(
                        f"auto_relogin_timeout={args.relogin_timeout_seconds}s current_url={page.url}"
                    )

        clicked = try_auto_click_login(page, args.auto_click_login and (not auto_mode))
        if clicked:
            page.wait_for_timeout(args.wait_ms)

        if (not auto_mode) and args.auto_fill_credentials:
            try_auto_fill_and_submit(page, True, shop_code)
            page.wait_for_timeout(args.wait_ms)

            # Attempt slider captcha after manual-mode credential submission too.
            try_slide_verification(
                page,
                enabled=args.auto_slide,
                detect_timeout_ms=args.slide_detect_timeout_ms,
                max_retries=args.slide_max_retries,
            )

        if not auto_mode:
            print("请在浏览器里手动完成淘宝登录验证，然后回到终端按回车保存 profile/state/cookies...")
            input()

        context.storage_state(path=str(state_file))
        cookies = context.cookies()
        cookie_file.write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"saved_profile={profile_dir}")
        print(f"saved_state={state_file}")
        print(f"saved_cookies={cookie_file}")
        print(f"saved_cookie_count={len(cookies)}")

        if auto_mode:
            print("auto_relogin=done")
        else:
            print("按回车关闭浏览器...")
            input()
        context.close()


if __name__ == "__main__":
    main()
