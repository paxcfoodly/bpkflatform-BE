"""
BPK Hub — Community Service (Post CRUD, Comment CRUD, Like/Scrap toggle)
"""
import logging

from sqlalchemy import select, func, or_, desc, asc, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import BoardType, PostStatus, ScrapTargetType, FileTargetType
from app.models.models import Post, Comment, Like, Scrap, File, User

logger = logging.getLogger("bpk.community")


class CommunityError(Exception):
    """Domain error for community operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class CommunityService:
    """Stateless community service — db session injected per method."""

    # ── Post CRUD ────────────────────────────────────────────────────────

    async def list_posts(
        self,
        db: AsyncSession,
        *,
        board_type: str | None = None,
        page: int = 1,
        limit: int = 20,
        search: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        user_id: str | None = None,
    ) -> dict:
        """Paginated post list with optional board_type filter, search, sorting."""
        base = select(Post).where(Post.status == PostStatus.ACTIVE)

        if board_type:
            try:
                base = base.where(Post.board_type == BoardType(board_type))
            except ValueError:
                raise CommunityError(f"유효하지 않은 게시판 유형입니다: {board_type}", 400)

        if search:
            term = f"%{search}%"
            base = base.where(
                or_(Post.title.ilike(term), Post.content.ilike(term))
            )

        # Count total
        count_q = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_q)).scalar() or 0

        # Sorting
        allowed_sort = {"created_at", "view_count", "like_count", "comment_count"}
        if sort_by not in allowed_sort:
            sort_by = "created_at"

        sort_col = getattr(Post, sort_by)
        # Pinned posts first, then sort
        if sort_order == "asc":
            base = base.order_by(desc(Post.is_pinned), asc(sort_col))
        else:
            base = base.order_by(desc(Post.is_pinned), desc(sort_col))

        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        # Execute with author eager load
        base = base.options(selectinload(Post.author))
        result = await db.execute(base)
        posts = result.scalars().all()

        # Liked/scrapped sets
        liked_ids: set[str] = set()
        scrapped_ids: set[str] = set()
        if user_id and posts:
            post_ids = [p.id for p in posts]

            like_rows = await db.execute(
                select(Like.post_id).where(Like.user_id == user_id, Like.post_id.in_(post_ids))
            )
            liked_ids = {r[0] for r in like_rows.all()}

            scrap_rows = await db.execute(
                select(Scrap.post_id).where(
                    Scrap.user_id == user_id,
                    Scrap.target_type == ScrapTargetType.POST,
                    Scrap.post_id.in_(post_ids),
                )
            )
            scrapped_ids = {r[0] for r in scrap_rows.all()}

        items = []
        for p in posts:
            items.append({
                "id": p.id,
                "board_type": p.board_type.value if hasattr(p.board_type, "value") else p.board_type,
                "title": p.title,
                "status": p.status.value if hasattr(p.status, "value") else p.status,
                "is_pinned": p.is_pinned,
                "author_nickname": p.author.name if p.author else "알 수 없음",
                "author_company": p.author.company_name if p.author else None,
                "view_count": p.view_count,
                "like_count": p.like_count,
                "comment_count": p.comment_count,
                "is_liked": p.id in liked_ids,
                "is_scrapped": p.id in scrapped_ids,
                "created_at": p.created_at,
            })

        return {"items": items, "total": total}

    async def get_post(
        self, db: AsyncSession, post_id: str, user_id: str | None = None
    ) -> dict:
        """Get post detail. Increments view_count atomically."""
        result = await db.execute(
            select(Post)
            .where(Post.id == post_id, Post.status != PostStatus.DELETED)
            .options(
                selectinload(Post.author),
                selectinload(Post.files),
            )
        )
        post = result.scalar_one_or_none()
        if not post:
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)

        # Read all attributes before flush
        detail = {
            "id": post.id,
            "board_type": post.board_type.value if hasattr(post.board_type, "value") else post.board_type,
            "title": post.title,
            "content": post.content,
            "status": post.status.value if hasattr(post.status, "value") else post.status,
            "is_pinned": post.is_pinned,
            "author": {
                "id": post.author.id,
                "name": post.author.name,
                "company_name": post.author.company_name,
            } if post.author else {"id": "", "name": "알 수 없음", "company_name": None},
            "view_count": post.view_count + 1,
            "like_count": post.like_count,
            "comment_count": post.comment_count,
            "is_liked": False,
            "is_scrapped": False,
            "files": [
                {
                    "id": f.id,
                    "url": f.url,
                    "original_name": f.original_name,
                    "mime_type": f.mime_type,
                    "size": f.size,
                }
                for f in post.files
            ],
            "created_at": post.created_at,
            "updated_at": post.updated_at,
        }

        # Atomic view_count increment — use commit to survive get_db rollback
        await db.execute(
            update(Post).where(Post.id == post_id).values(view_count=Post.view_count + 1)
        )
        await db.commit()

        # Check like/scrap
        if user_id:
            like_res = await db.execute(
                select(Like).where(Like.user_id == user_id, Like.post_id == post_id)
            )
            detail["is_liked"] = like_res.scalar_one_or_none() is not None

            scrap_res = await db.execute(
                select(Scrap).where(
                    Scrap.user_id == user_id,
                    Scrap.target_type == ScrapTargetType.POST,
                    Scrap.post_id == post_id,
                )
            )
            detail["is_scrapped"] = scrap_res.scalar_one_or_none() is not None

        return detail

    async def create_post(self, db: AsyncSession, user_id: str, data) -> dict:
        """Create a new post."""
        post = Post(
            board_type=data.board_type,
            title=data.title,
            content=data.content,
            author_id=user_id,
            status=PostStatus.ACTIVE,
        )
        db.add(post)
        await db.flush()

        # Reload for author info
        result = await db.execute(
            select(Post).where(Post.id == post.id).options(selectinload(Post.author))
        )
        post = result.scalar_one()

        return {
            "id": post.id,
            "board_type": post.board_type.value,
            "title": post.title,
            "content": post.content,
            "status": post.status.value,
            "is_pinned": post.is_pinned,
            "author": {
                "id": post.author.id,
                "name": post.author.name,
                "company_name": post.author.company_name,
            },
            "view_count": post.view_count,
            "like_count": post.like_count,
            "comment_count": post.comment_count,
            "is_liked": False,
            "is_scrapped": False,
            "files": [],
            "created_at": post.created_at,
            "updated_at": post.updated_at,
        }

    async def update_post(self, db: AsyncSession, user_id: str, post_id: str, data) -> dict:
        """Update a post. Only the author can edit."""
        result = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        post = result.scalar_one_or_none()
        if not post:
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)
        if post.author_id != user_id:
            raise CommunityError("수정 권한이 없습니다.", 403)

        if data.title is not None:
            post.title = data.title
        if data.content is not None:
            post.content = data.content

        await db.flush()

        # Reload with relations
        result = await db.execute(
            select(Post)
            .where(Post.id == post_id)
            .options(selectinload(Post.author), selectinload(Post.files))
        )
        post = result.scalar_one()

        return {
            "id": post.id,
            "board_type": post.board_type.value,
            "title": post.title,
            "content": post.content,
            "status": post.status.value,
            "is_pinned": post.is_pinned,
            "author": {
                "id": post.author.id,
                "name": post.author.name,
                "company_name": post.author.company_name,
            },
            "view_count": post.view_count,
            "like_count": post.like_count,
            "comment_count": post.comment_count,
            "is_liked": False,
            "is_scrapped": False,
            "files": [
                {
                    "id": f.id,
                    "url": f.url,
                    "original_name": f.original_name,
                    "mime_type": f.mime_type,
                    "size": f.size,
                }
                for f in post.files
            ],
            "created_at": post.created_at,
            "updated_at": post.updated_at,
        }

    async def delete_post(self, db: AsyncSession, user_id: str, post_id: str) -> None:
        """Soft-delete a post. Only author can delete."""
        result = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        post = result.scalar_one_or_none()
        if not post:
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)
        if post.author_id != user_id:
            raise CommunityError("삭제 권한이 없습니다.", 403)

        post.status = PostStatus.DELETED
        await db.flush()
        logger.info("Post %s soft-deleted by user %s", post_id, user_id)

    # ── Comment CRUD ─────────────────────────────────────────────────────

    async def list_comments(self, db: AsyncSession, post_id: str) -> list[dict]:
        """Get all comments for a post, organized as tree (1 depth)."""
        # Verify post exists
        post_res = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        if not post_res.scalar_one_or_none():
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)

        result = await db.execute(
            select(Comment)
            .where(Comment.post_id == post_id)
            .options(selectinload(Comment.author))
            .order_by(asc(Comment.created_at))
        )
        all_comments = result.scalars().all()

        # Build tree: top-level comments with replies
        comments_by_id = {}
        top_level = []

        for c in all_comments:
            item = {
                "id": c.id,
                "content": c.content if not c.is_deleted else "삭제된 댓글입니다.",
                "author_nickname": c.author.name if c.author else "알 수 없음",
                "author_company": c.author.company_name if c.author else None,
                "is_deleted": c.is_deleted,
                "parent_id": c.parent_id,
                "replies": [],
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            }
            comments_by_id[c.id] = item
            if c.parent_id is None:
                top_level.append(item)

        # Attach replies to parents
        for c in all_comments:
            if c.parent_id and c.parent_id in comments_by_id:
                comments_by_id[c.parent_id]["replies"].append(comments_by_id[c.id])

        return top_level

    async def create_comment(self, db: AsyncSession, user_id: str, post_id: str, data) -> dict:
        """Create a comment or reply (1-depth only)."""
        # Verify post
        post_res = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        if not post_res.scalar_one_or_none():
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)

        # Validate parent for 1-depth limit
        if data.parent_id:
            parent_res = await db.execute(
                select(Comment).where(Comment.id == data.parent_id, Comment.post_id == post_id)
            )
            parent = parent_res.scalar_one_or_none()
            if not parent:
                raise CommunityError("부모 댓글을 찾을 수 없습니다.", 404)
            if parent.parent_id is not None:
                raise CommunityError("대댓글에는 답글을 달 수 없습니다. (1단계까지만 허용)", 400)

        comment = Comment(
            content=data.content,
            post_id=post_id,
            author_id=user_id,
            parent_id=data.parent_id,
        )
        db.add(comment)
        await db.flush()

        # Atomic comment_count increment
        await db.execute(
            update(Post).where(Post.id == post_id).values(comment_count=Post.comment_count + 1)
        )

        # Reload with author
        result = await db.execute(
            select(Comment).where(Comment.id == comment.id).options(selectinload(Comment.author))
        )
        comment = result.scalar_one()

        return {
            "id": comment.id,
            "content": comment.content,
            "author_nickname": comment.author.name,
            "author_company": comment.author.company_name,
            "is_deleted": comment.is_deleted,
            "parent_id": comment.parent_id,
            "replies": [],
            "created_at": comment.created_at,
            "updated_at": comment.updated_at,
        }

    async def update_comment(self, db: AsyncSession, user_id: str, comment_id: str, data) -> dict:
        """Update a comment. Only author can edit."""
        result = await db.execute(
            select(Comment)
            .where(Comment.id == comment_id, Comment.is_deleted == False)
            .options(selectinload(Comment.author))
        )
        comment = result.scalar_one_or_none()
        if not comment:
            raise CommunityError("댓글을 찾을 수 없습니다.", 404)
        if comment.author_id != user_id:
            raise CommunityError("수정 권한이 없습니다.", 403)

        comment.content = data.content
        await db.flush()

        # Reload
        result = await db.execute(
            select(Comment).where(Comment.id == comment_id).options(selectinload(Comment.author))
        )
        comment = result.scalar_one()

        return {
            "id": comment.id,
            "content": comment.content,
            "author_nickname": comment.author.name,
            "author_company": comment.author.company_name,
            "is_deleted": comment.is_deleted,
            "parent_id": comment.parent_id,
            "replies": [],
            "created_at": comment.created_at,
            "updated_at": comment.updated_at,
        }

    async def delete_comment(self, db: AsyncSession, user_id: str, comment_id: str) -> None:
        """Soft-delete a comment. Decrements comment_count."""
        result = await db.execute(
            select(Comment).where(Comment.id == comment_id, Comment.is_deleted == False)
        )
        comment = result.scalar_one_or_none()
        if not comment:
            raise CommunityError("댓글을 찾을 수 없습니다.", 404)
        if comment.author_id != user_id:
            raise CommunityError("삭제 권한이 없습니다.", 403)

        comment.is_deleted = True
        await db.flush()

        # Atomic comment_count decrement
        await db.execute(
            update(Post)
            .where(Post.id == comment.post_id)
            .values(comment_count=func.max(Post.comment_count - 1, 0))
        )
        logger.info("Comment %s soft-deleted by user %s", comment_id, user_id)

    # ── Like toggle ──────────────────────────────────────────────────────

    async def toggle_like(self, db: AsyncSession, user_id: str, post_id: str) -> dict:
        """Toggle like on a post. Returns is_liked + like_count."""
        # Verify post exists
        post_res = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        if not post_res.scalar_one_or_none():
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)

        # Check existing like
        like_res = await db.execute(
            select(Like).where(Like.user_id == user_id, Like.post_id == post_id)
        )
        existing = like_res.scalar_one_or_none()

        if existing:
            await db.delete(existing)
            await db.execute(
                update(Post)
                .where(Post.id == post_id)
                .values(like_count=func.max(Post.like_count - 1, 0))
            )
            await db.flush()
            # Read updated count
            count_res = await db.execute(select(Post.like_count).where(Post.id == post_id))
            count = count_res.scalar() or 0
            return {"is_liked": False, "like_count": count}
        else:
            like = Like(user_id=user_id, post_id=post_id)
            db.add(like)
            await db.execute(
                update(Post)
                .where(Post.id == post_id)
                .values(like_count=Post.like_count + 1)
            )
            await db.flush()
            count_res = await db.execute(select(Post.like_count).where(Post.id == post_id))
            count = count_res.scalar() or 0
            return {"is_liked": True, "like_count": count}

    # ── Scrap toggle ─────────────────────────────────────────────────────

    async def toggle_scrap(self, db: AsyncSession, user_id: str, post_id: str) -> dict:
        """Toggle scrap on a post. Returns is_scrapped + message."""
        # Verify post exists
        post_res = await db.execute(
            select(Post).where(Post.id == post_id, Post.status != PostStatus.DELETED)
        )
        if not post_res.scalar_one_or_none():
            raise CommunityError("게시글을 찾을 수 없습니다.", 404)

        # Check existing scrap
        scrap_res = await db.execute(
            select(Scrap).where(
                Scrap.user_id == user_id,
                Scrap.target_type == ScrapTargetType.POST,
                Scrap.post_id == post_id,
            )
        )
        existing = scrap_res.scalar_one_or_none()

        if existing:
            await db.delete(existing)
            await db.flush()
            return {"is_scrapped": False, "message": "스크랩이 해제되었습니다."}
        else:
            scrap = Scrap(
                user_id=user_id,
                target_type=ScrapTargetType.POST,
                post_id=post_id,
            )
            db.add(scrap)
            await db.flush()
            return {"is_scrapped": True, "message": "스크랩에 추가되었습니다."}
