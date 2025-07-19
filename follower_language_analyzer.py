#!/usr/bin/env python3
"""
Follower Language Analyzer for Mastodon and Bluesky

Usage:
    python analyzer.py mastodon
    python analyzer.py bluesky
    python analyzer.py both

Configuration: Edit the constants below with your credentials.
"""

# IMPORT MODULES
import sys
import time
from collections import Counter
import requests
import re
from langdetect import detect, detect_langs

# ================== CONFIGURATION ==================
# Mastodon Configuration
MASTODON_ACCESS_TOKEN = "your_token_here"
MASTODON_API_BASE_URL = "your_instance_URL"

# Bluesky Configuration  
BLUESKY_USERNAME = "your_handle.bsky.social"
BLUESKY_PASSWORD = "your_password"

# Analysis Settings
MAX_POSTS_PER_USER = 10
CONFIDENCE_THRESHOLD = 0.7
MIN_TEXT_LENGTH = 50
# ===================================================

# FUNCTIONS

class SocialMediaAnalyzer:

    def __init__(self):
        self.lang_names = {
            'it': 'Italian',
            'en': 'English', 
            'es': 'Spanish',
            'fr': 'French',
            'de': 'German',
            'pt': 'Portuguese',
            'nl': 'Dutch',
            'ja': 'Japanese',
            'ko': 'Korean',
            'zh': 'Chinese',
            'ar': 'Arabic',
            'ru': 'Russian',
        }
    
    def analyze_posts_languages(self, posts_text_list):
        """Analyze language of multiple posts and return most frequent language"""
        if not posts_text_list:
            return None, "no_posts"
        language_votes = Counter()
        valid_posts = 0
        for i, post_text in enumerate(posts_text_list):
            if len(post_text.strip()) < 20:
                continue
            try:
                detected_lang = detect(post_text)
                confidence_langs = detect_langs(post_text)
                confidence = max([lang.prob for lang in confidence_langs])
                if confidence > CONFIDENCE_THRESHOLD:
                    language_votes[detected_lang] += 1
                    valid_posts += 1
            except:
                continue
        if valid_posts == 0:
            return None, "no_valid_posts"
        if not language_votes:
            return None, "no_confident_detections"
        most_common_lang = language_votes.most_common(1)[0]
        language = most_common_lang[0]
        votes = most_common_lang[1]
        percentage = (votes / valid_posts) * 100
        return language, f"{votes}/{valid_posts}_posts_{percentage:.0f}%"
    
    def print_results_table(self, results, platform):
        """Print results in a clean table format"""
        print(f"\n{'='*60}")
        print(f"{platform.upper()} LANGUAGE ANALYSIS RESULTS")
        print(f"{'='*60}")
        analyzed = results['analyzed']
        undetermined = results['undetermined']
        filtered_out = results['filtered_out']
        total_processed = analyzed + undetermined + filtered_out
        print(f"Users processed: {total_processed}")
        print(f"Users filtered out (inactive): {filtered_out}")
        print(f"Users analyzed: {analyzed}")
        print(f"Users with undetermined language: {undetermined}")
        if analyzed == 0:
            print("No users could be analyzed for language.")
            return
        print(f"\nLanguage Distribution:")
        print(f"{'Language':<15} {'Count':<8} {'Percentage':<10}")
        print(f"{'-'*35}")
        for lang, count in results['languages'].most_common():
            lang_name = self.lang_names.get(lang, f"Other ({lang})")
            percentage = (count / analyzed) * 100
            print(f"{lang_name:<15} {count:<8} {percentage:>6.1f}%")

class MastodonAnalyzer(SocialMediaAnalyzer):

    def __init__(self, access_token, api_base_url):
        super().__init__()
        self.access_token = access_token
        self.api_base_url = api_base_url
        try:
            from mastodon import Mastodon
            self.mastodon = Mastodon(
                access_token=access_token,
                api_base_url=api_base_url
            )
            self.my_id = self.mastodon.me()['id']
        except ImportError:
            print("Error: mastodon.py library not found. Install with: pip install Mastodon.py")
            sys.exit(1)
        except Exception as e:
            print(f"Error initializing Mastodon: {e}")
            sys.exit(1)
    
    def get_all_followers(self):
        """Get all followers using Link header pagination"""
        print("Retrieving all Mastodon followers...")
        followers = []
        seen_ids = set()
        api_url = f"{self.api_base_url}/api/v1/accounts/{self.my_id}/followers?limit=80"
        page = 0
        while api_url:
            page += 1
            print(f"Fetching page {page}...")
            try:
                headers = {
                    'Authorization': f'Bearer {self.access_token}',
                    'User-Agent': 'SocialAnalyzer/1.0'
                }
                response = requests.get(api_url, headers=headers, timeout=30)
                if response.status_code != 200:
                    print(f"HTTP error {response.status_code}")
                    break
                follower_batch = response.json()
                if not follower_batch:
                    break
                new_count = 0
                for follower in follower_batch:
                    if follower['id'] not in seen_ids:
                        seen_ids.add(follower['id'])
                        followers.append(follower)
                        new_count += 1
                print(f"Added {new_count} new followers (total: {len(followers)})")
                link_header = response.headers.get('Link', '')
                next_url = None
                if 'rel="next"' in link_header:
                    match = re.search(r'<([^>]+)>;\s*rel="next"', link_header)
                    if match:
                        next_url = match.group(1)
                api_url = next_url
                time.sleep(1)
            except Exception as e:
                print(f"Error on page {page}: {e}")
                break
        print(f"Retrieved {len(followers)} total followers")
        return followers
    
    def get_user_posts_with_activity_check(self, user_id, username):
        """Get user's recent posts and check activity in one call"""
        try:
            from datetime import datetime, timedelta
            six_months_ago = datetime.now() - timedelta(days=180)
            posts = self.mastodon.account_statuses(
                user_id,
                limit=MAX_POSTS_PER_USER,
                exclude_replies=True,
                exclude_reblogs=True
            )
            if not posts:
                return None, "no_posts", False, "no_posts"
            recent_posts_count = 0
            posts_text = []
            for post in posts:
                try:
                    created_at = post['created_at']
                    if isinstance(created_at, str):
                        if created_at.endswith('Z'):
                            created_at = created_at[:-1] + '+00:00'
                        elif '+' in created_at or created_at.endswith('UTC'):
                            created_at = created_at.replace(' UTC', '+00:00')
                        post_date = datetime.fromisoformat(created_at)
                    else:
                        post_date = created_at
                    if post_date.tzinfo is None:
                        post_date = post_date.replace(tzinfo=datetime.now().astimezone().tzinfo)
                    if post_date >= six_months_ago:
                        recent_posts_count += 1
                except Exception:
                    recent_posts_count += 1
                content = post['content']
                if content:
                    clean_text = re.sub('<[^<]+?>', '', content).strip()
                    if clean_text and len(clean_text) > 10:
                        posts_text.append(clean_text)
            is_active = recent_posts_count >= 6
            activity_reason = f"{recent_posts_count}_posts_6months"
            if not is_active:
                return None, f"inactive_{activity_reason}", False, activity_reason
            if not posts_text:
                return None, "no_text_content", True, activity_reason
            return posts_text, "ok", True, activity_reason
        except Exception as e:
            return None, f"api_error_{str(e)[:30]}", False, "error"
    
    def analyze_followers(self):
        """Analyze language of all followers with activity filter"""
        followers = self.get_all_followers()
        results = {
            'analyzed': 0,
            'undetermined': 0,
            'filtered_out': 0,
            'languages': Counter()
        }
        print(f"\nAnalyzing {len(followers)} followers with activity filter...")
        print("Filter: At least 6 posts in last 6 months")
        for i, follower in enumerate(followers, 1):
            username = follower['username']
            print(f"[{i}/{len(followers)}] @{username}: ", end="")
            posts_text, status, is_active, activity_reason = self.get_user_posts_with_activity_check(follower['id'], username)
            if not is_active:
                print(f"filtered_out ({activity_reason})")
                results['filtered_out'] += 1
                continue
            if posts_text is None:
                print(f"skipped ({status}) - active ({activity_reason})")
                results['undetermined'] += 1
                continue
            language, reason = self.analyze_posts_languages(posts_text)
            if language:
                results['languages'][language] += 1
                results['analyzed'] += 1
                lang_name = self.lang_names.get(language, language)
                print(f"{lang_name} ({reason}) - active ({activity_reason})")
            else:
                results['undetermined'] += 1
                print(f"undetermined ({reason}) - active ({activity_reason})")
            time.sleep(1)
        return results

class BlueskyAnalyzer(SocialMediaAnalyzer):

    def __init__(self, username, password):
        super().__init__()
        try:
            from atproto import Client
            self.client = Client()
            self.client.login(username, password)
            self.my_did = self.client.me.did
            print(f"Logged into Bluesky as {username}")
        except ImportError:
            print("Error: atproto library not found. Install with: pip install atproto")
            sys.exit(1)
        except Exception as e:
            print(f"Error logging into Bluesky: {e}")
            sys.exit(1)
    
    def get_all_followers(self):
        """Get all followers"""
        print("Retrieving all Bluesky followers...")
        followers = []
        cursor = None
        page = 0
        while True:
            page += 1
            print(f"Fetching page {page}...")
            try:
                response = self.client.get_followers(
                    actor=self.my_did,
                    limit=100,
                    cursor=cursor
                )
                if not response.followers:
                    break
                followers.extend(response.followers)
                print(f"Added {len(response.followers)} followers (total: {len(followers)})")
                if not response.cursor:
                    break
                cursor = response.cursor
                time.sleep(0.5)
            except Exception as e:
                print(f"Error on page {page}: {e}")
                break
        print(f"Retrieved {len(followers)} total followers")
        return followers
    
    def has_consistent_activity(self, follower):
        """Check if user has at least 6 posts in last 6 months"""
        try:
            from datetime import datetime, timedelta
            six_months_ago = datetime.now().replace(tzinfo=datetime.now().astimezone().tzinfo) - timedelta(days=180)
            response = self.client.get_author_feed(
                actor=follower.did,
                limit=MAX_POSTS_PER_USER,
                filter='posts_no_replies'
            )
            if not response.feed:
                return False, "no_posts"
            recent_posts = 0
            for item in response.feed:
                try:
                    if not hasattr(item, 'post') or not item.post or not hasattr(item.post, 'record'):
                        continue
                    post = item.post
                    created_at = post.record.created_at
                    if isinstance(created_at, str):
                        if created_at.endswith('Z'):
                            created_at = created_at[:-1] + '+00:00'
                        elif '+' in created_at or created_at.endswith('UTC'):
                            created_at = created_at.replace(' UTC', '+00:00')
                        
                        try:
                            post_date = datetime.fromisoformat(created_at)
                        except ValueError:
                            from dateutil.parser import parse
                            post_date = parse(created_at)
                            if post_date.tzinfo is None:
                                post_date = post_date.replace(tzinfo=datetime.now().astimezone().tzinfo)
                    else:
                        post_date = created_at
                    if post_date.tzinfo is None:
                        post_date = post_date.replace(tzinfo=six_months_ago.tzinfo)
                    if post_date >= six_months_ago:
                        recent_posts += 1
                except Exception as date_error:
                    recent_posts += 1
                    continue
            is_active = recent_posts >= 6
            return is_active, f"{recent_posts}_posts_6months" 
        except Exception as e:
            return False, f"error_{str(e)[:30]}"
    
    def get_user_posts(self, follower):
        """Get user's recent posts with better error handling"""
        try:
            response = self.client.get_author_feed(
                actor=follower.did,
                limit=MAX_POSTS_PER_USER,
                filter='posts_no_replies'
            )
            if not response.feed:
                return None, "no_posts"
            posts_text = []
            for item in response.feed:
                try:
                    if not hasattr(item, 'post') or not item.post:
                        continue
                    if hasattr(item.post, 'record') and hasattr(item.post.record, 'text'):
                        text_content = item.post.record.text
                        if text_content:
                            clean_text = text_content.strip()
                            if clean_text and len(clean_text) > 10:
                                posts_text.append(clean_text)       
                except Exception:
                    continue
            if not posts_text:
                return None, "no_text_content"
            return posts_text, "ok"
        except Exception as e:
            return None, f"api_error_{str(e)[:30]}"
        
    def analyze_followers(self):
        """Analyze language of all followers with activity filter"""
        followers = self.get_all_followers()
        results = {
            'analyzed': 0,
            'undetermined': 0,
            'filtered_out': 0,
            'languages': Counter()
        }
        print(f"\nAnalyzing {len(followers)} followers with activity filter...")
        print("Filter: At least 6 posts in last 6 months")
        for i, follower in enumerate(followers, 1):
            handle = follower.handle
            print(f"[{i}/{len(followers)}] @{handle}: ", end="")
            is_active, activity_reason = self.has_consistent_activity(follower)
            if not is_active:
                print(f"filtered_out ({activity_reason})")
                results['filtered_out'] += 1
                continue
            posts_text, status = self.get_user_posts(follower)
            if posts_text is None:
                print(f"skipped ({status}) - active ({activity_reason})")
                results['undetermined'] += 1
                continue
            language, reason = self.analyze_posts_languages(posts_text)
            if language:
                results['languages'][language] += 1
                results['analyzed'] += 1
                lang_name = self.lang_names.get(language, language)
                print(f"{lang_name} ({reason}) - active ({activity_reason})")
            else:
                results['undetermined'] += 1
                print(f"undetermined ({reason}) - active ({activity_reason})")
            time.sleep(1)
        return results

def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ['mastodon', 'bluesky', 'both']:
        print("Usage:")
        print("  python analyzer.py mastodon")
        print("  python analyzer.py bluesky") 
        print("  python analyzer.py both")
        sys.exit(1)
    platform = sys.argv[1]
    if platform in ['mastodon', 'both']:
        if MASTODON_ACCESS_TOKEN == "your_token_here":
            print("Error: Configure MASTODON_ACCESS_TOKEN in the script")
            sys.exit(1)
    if platform in ['bluesky', 'both']:
        if BLUESKY_USERNAME == "your_handle.bsky.social":
            print("Error: Configure BLUESKY_USERNAME and BLUESKY_PASSWORD in the script")
            sys.exit(1)
    try:
        import langdetect
    except ImportError:
        print("Error: langdetect library not found. Install with: pip install langdetect")
        sys.exit(1)
    analyzer = SocialMediaAnalyzer()
    if platform in ['mastodon', 'both']:
        mastodon_analyzer = MastodonAnalyzer(MASTODON_ACCESS_TOKEN, MASTODON_API_BASE_URL)
        mastodon_results = mastodon_analyzer.analyze_followers()
        mastodon_analyzer.print_results_table(mastodon_results, 'Mastodon')
    if platform in ['bluesky', 'both']:
        bluesky_analyzer = BlueskyAnalyzer(BLUESKY_USERNAME, BLUESKY_PASSWORD)
        bluesky_results = bluesky_analyzer.analyze_followers()
        bluesky_analyzer.print_results_table(bluesky_results, 'Bluesky')

if __name__ == "__main__":
    main()