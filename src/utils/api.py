"""JSONPlaceholder API client for fetching blog posts."""

import logging
from dataclasses import dataclass
from typing import List, Optional
import requests

logger = logging.getLogger(__name__)

API_BASE_URL = "https://jsonplaceholder.typicode.com"


@dataclass
class Post:
    """Represents a blog post from JSONPlaceholder."""
    id: int
    user_id: int
    title: str
    body: str


class JSONPlaceholderAPI:
    """Client for the JSONPlaceholder API."""
    
    def __init__(self, base_url: str = API_BASE_URL, timeout: int = 10):
        """
        Initialize the API client.
        
        Args:
            base_url: API base URL
            timeout: Request timeout in seconds
        """
        self.base_url = base_url
        self.timeout = timeout
        self._cache: Optional[List[Post]] = None
        
        logger.info(f"JSONPlaceholderAPI initialized: {base_url}")
    
    def fetch_posts(self, limit: int = 10) -> List[Post]:
        """
        Fetch posts from the API.
        
        Args:
            limit: Maximum number of posts to fetch
        
        Returns:
            List of Post objects
        """
        logger.info(f"Fetching up to {limit} posts from API...")
        
        try:
            response = requests.get(
                f"{self.base_url}/posts",
                timeout=self.timeout
            )
            response.raise_for_status()
            
            data = response.json()
            posts = [
                Post(
                    id=item["id"],
                    user_id=item["userId"],
                    title=item["title"],
                    body=item["body"]
                )
                for item in data[:limit]
            ]
            
            self._cache = posts
            logger.info(f"Fetched {len(posts)} posts successfully")
            return posts
            
        except requests.RequestException as e:
            logger.error(f"API request failed: {e}")
            
            # Return cached data if available
            if self._cache:
                logger.info("Returning cached posts")
                return self._cache[:limit]
            
            # Return fallback dummy data
            logger.info("Returning fallback dummy posts")
            return self._get_fallback_posts(limit)
    
    def fetch_post(self, post_id: int) -> Optional[Post]:
        """
        Fetch a single post by ID.
        
        Args:
            post_id: Post ID
        
        Returns:
            Post object or None if not found
        """
        logger.info(f"Fetching post {post_id}...")
        
        try:
            response = requests.get(
                f"{self.base_url}/posts/{post_id}",
                timeout=self.timeout
            )
            response.raise_for_status()
            
            item = response.json()
            return Post(
                id=item["id"],
                user_id=item["userId"],
                title=item["title"],
                body=item["body"]
            )
            
        except requests.RequestException as e:
            logger.error(f"Failed to fetch post {post_id}: {e}")
            return None
    
    def _get_fallback_posts(self, limit: int) -> List[Post]:
        """
        Get fallback dummy posts when API is unavailable.
        
        Args:
            limit: Number of posts to return
        
        Returns:
            List of dummy Post objects
        """
        fallback_posts = [
            Post(
                id=i,
                user_id=1,
                title=f"Sample Post {i}",
                body=f"This is the body of sample post {i}. "
                     f"The API was unavailable, so this fallback content is being used instead. "
                     f"In a real scenario, this would contain the actual blog post content."
            )
            for i in range(1, limit + 1)
        ]
        return fallback_posts
    
    def test_connection(self) -> bool:
        """
        Test the API connection.
        
        Returns:
            True if API is reachable
        """
        try:
            response = requests.get(
                f"{self.base_url}/posts/1",
                timeout=5
            )
            return response.status_code == 200
        except requests.RequestException:
            return False
