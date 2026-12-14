#!/usr/bin/env python3
"""Try candidate passwords (one per line on stdin) against a login form.

FOR AUTHORIZED USE ONLY: point this at a local app or a system you own /
are explicitly permitted to test. It is intentionally neutral -- there are
no baked-in URLs or error strings for any real third-party service.
"""

import argparse
import sys
import time

from splinter import Browser


def build_parser():
    p = argparse.ArgumentParser(
        description="Test candidate passwords from stdin against a login form."
    )
    p.add_argument("username", help="username/email to test")
    p.add_argument(
        "--url",
        default="http://127.0.0.1:5000/login",
        help="login page URL (default: a local test server)",
    )
    p.add_argument("--username-field", default="username")
    p.add_argument("--password-field", default="password")
    p.add_argument("--submit-text", default="Log in")
    p.add_argument("--login-link-text", default=None,
                   help="text of a link that opens the login form, if needed")
    p.add_argument("--failure-text", action="append", default=[],
                   help="text shown after a failed login (repeatable)")
    p.add_argument("--success-text", action="append", default=[],
                   help="text shown only after a successful login (repeatable)")
    p.add_argument("--rate-limit-text", default=None,
                   help="text shown when the target throttles requests")
    p.add_argument("--rate-limit-wait", type=int, default=0,
                   help="seconds to sleep when throttled (0 = stop instead)")
    p.add_argument("--settle", type=float, default=1.0,
                   help="seconds to wait for the page after each submit")
    p.add_argument("--min-length", type=int, default=6,
                   help="skip candidates shorter than this")
    return p


def is_success(browser, args, login_url):
    """A login counts as success only on positive evidence, not merely the
    absence of an error message (the old code's False-positive bug)."""
    if any(browser.is_text_present(t) for t in args.failure_text):
        return False
    if args.success_text and any(browser.is_text_present(t) for t in args.success_text):
        return True
    if browser.url != login_url:  # navigated away from the login page
        return True
    return False


def main(argv=None):
    args = build_parser().parse_args(argv)

    with Browser("firefox", headless=True) as browser:
        browser.visit(args.url)

        if args.login_link_text:
            browser.find_by_text(args.login_link_text).first.click()
            time.sleep(args.settle)

        # Compare against the URL of the open login form, captured after any
        # link click, so navigation is a reliable success signal.
        login_url = browser.url

        for raw in sys.stdin:
            # BUG FIX: stdin lines carry a trailing newline; it must be removed
            # before both the length check and the form fill.
            password = raw.rstrip("\r\n")
            if len(password) < args.min_length:
                print("Skipping short candidate: %r" % password)
                continue

            print("Testing candidate: %r" % password)

            # Re-find elements every attempt: after a failed submit the DOM is
            # re-rendered and previously captured element references go stale.
            user_field = browser.find_by_name(args.username_field).first
            pass_field = browser.find_by_name(args.password_field).first
            submit = browser.find_by_text(args.submit_text).first

            user_field.fill(args.username)
            pass_field.fill(password)
            submit.click()
            time.sleep(args.settle)  # let the page settle before inspecting it

            if args.rate_limit_text and browser.is_text_present(args.rate_limit_text):
                if args.rate_limit_wait <= 0:
                    print("Throttled; stopping (set --rate-limit-wait to retry).")
                    break
                print("Throttled; waiting %ds." % args.rate_limit_wait)
                time.sleep(args.rate_limit_wait)
                # Refresh elements for the post-throttle page.
                browser.visit(args.url)
                if args.login_link_text:
                    browser.find_by_text(args.login_link_text).first.click()
                    time.sleep(args.settle)
                login_url = browser.url
                continue

            if is_success(browser, args, login_url):
                # BUG FIX: report the verified value, not the loop variable
                # (which is undefined when stdin is empty).
                print("Password for %s = %r" % (args.username, password))
                return 0

        print("Unable to find a working password for %s." % args.username)
        return 1


if __name__ == "__main__":
    sys.exit(main())
    
