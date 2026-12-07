"""Fixed topic vocabulary for sermon tagging.

Doctrine follows the chapters of the 1689 Second London Baptist Confession;
Christian-life topics follow how Desiring God and Grace to You group their
libraries. The AI may only pick from this list (no tag sprawl), and staff
choose from it when editing. No name may be a substring of another: the
sermon list filter matches substrings (tests/test_sermon_analysis.py).
"""

CONTENT_TYPES = ("sermon", "discussion", "other")

TOPICS: tuple[str, ...] = (
    # Doctrine
    "Scripture",
    "The Trinity",
    "Sovereignty of God",
    "Creation",
    "Providence",
    "Sin and the Fall",
    "Covenant Theology",
    "Person of Christ",
    "The Cross and Atonement",
    "The Holy Spirit",
    "Election and Predestination",
    "Regeneration",
    "Justification",
    "Adoption",
    "Sanctification",
    "Saving Faith",
    "Repentance",
    "Good Works",
    "Perseverance and Assurance",
    "Law of God",
    "The Gospel",
    "Christian Liberty",
    "Worship",
    "The Lord's Day",
    "The Church",
    "Church Leadership",
    "Baptism",
    "The Lord's Supper",
    "Death and Resurrection",
    "Return of Christ",
    "Judgment and Eternity",
    # Christian life
    "Prayer",
    "Holiness",
    "Suffering and Trials",
    "Joy",
    "Grace",
    "Glory of God",
    "Humility",
    "Temptation",
    "Idolatry",
    "Love",
    "Fellowship",
    "Evangelism",
    "Missions",
    "Discipleship",
    "Bible Intake",
    "Marriage",
    "Parenting and Family",
    "Manhood and Womanhood",
    "Work and Vocation",
    "Money and Stewardship",
    "Anxiety and Fear",
    "Contentment",
    "Forgiveness",
    "Hope",
    "Government and Society",
    "Sexual Ethics",
    "False Teaching",
    "Apologetics",
)
