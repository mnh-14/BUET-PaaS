"""""
Collections:
  - projects          one document per student project
  - deployments       one document per build attempt (many per project)
  - GitHub commit heads are checked on demand and stored on projects

Connection:
  Reads MONGO_URI and MONGO_DB from the .env file.
"""

import os
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.collection import Collection
from dotenv import load_dotenv

load_dotenv() 

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB  = os.getenv("MONGO_DB",  "buetpaas")


_client: MongoClient = None


def get_client() -> MongoClient:
    """Returns the shared MongoClient, creating it on first call."""
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client


def get_db():
    """Returns the buetpaas database handle."""
    return get_client()[MONGO_DB]


def projects_col() -> Collection:
    return get_db()["projects"]

def deployments_col() -> Collection:
    return get_db()["deployments"]

def users_col() -> Collection:
    return get_db()["users"]

def security_events_col() -> Collection:
    """
    One document per security incident, notified by the Deployer after
    handling a Falco alert.
    """
    return get_db()["security_events"]

def github_installations_col() -> Collection:
    return get_db()["github_installations"]

def github_connections_col() -> Collection:
    return get_db()["github_connections"]

def github_oauth_states_col() -> Collection:
    return get_db()["github_oauth_states"]


def init_indexes():
    users_col().create_index("user_id", unique=True)
    users_col().create_index("email",   unique=True)

    projects_col().create_index("project_id", unique=True)
    projects_col().create_index("user_id")
    projects_col().create_index([("created_at", DESCENDING)])
    projects_col().create_index(
        [("namespace", ASCENDING), ("app_name", ASCENDING)],
        unique=True,
        partialFilterExpression={
            "namespace": {"$type": "string"},
            "app_name": {"$type": "string"},
        },
    )

    
    deployments_col().create_index("deployment_id", unique=True)
    deployments_col().create_index("project_id")                      
    deployments_col().create_index([("project_id", ASCENDING),
                                    ("deployed_at", DESCENDING)])     
    deployments_col().create_index("status")
    deployments_col().create_index("deployer.build_reference")
    github_installations_col().create_index("installation_id", unique=True)
    github_connections_col().create_index(
        [("user_id", ASCENDING), ("installation_id", ASCENDING)], unique=True
    )
    github_connections_col().create_index("installation_id")
    github_oauth_states_col().create_index("state_hash", unique=True)
    github_oauth_states_col().create_index("expires_at", expireAfterSeconds=0)
    security_events_col().create_index("alert_uuid", unique=True)
    security_events_col().create_index([("k8s_namespace", ASCENDING),
                                        ("received_at", DESCENDING)])
    projects_col().create_index(
        [
            ("github_installation_id", ASCENDING),
            ("github_repo_id", ASCENDING),
            ("deploy_branch", ASCENDING),
        ]
    )

    print("MongoDB indexes initialized.")


def ping():
    """
    Checks that MongoDB is reachable.
    Called at startup — raises an exception if the DB is down.
    """
    get_client().admin.command("ping")
