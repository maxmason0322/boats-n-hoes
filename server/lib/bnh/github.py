"""Minimal GitHub REST + GraphQL client (Issues, refs, Projects v2)."""
import json

from . import config, http

API = "https://api.github.com"


class GitHub:
    def __init__(self, token=None, repo=config.REPO):
        self.token = token if token is not None else config.get("GITHUB_TOKEN")
        self.repo = repo

    def _headers(self):
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def rest(self, method, path, body=None):
        url = path if path.startswith("http") else f"{API}{path}"
        raw = http.request(url, method=method, data=body, headers=self._headers())
        return json.loads(raw) if raw else None

    def graphql(self, query, **variables):
        if not self.token:
            raise RuntimeError("GITHUB_TOKEN is required for this action")
        out = self.rest("POST", "/graphql", {"query": query, "variables": variables})
        if out.get("errors"):
            raise RuntimeError(f"GraphQL error: {out['errors']}")
        return out["data"]

    # --- branches ---
    def branch_sha(self, branch):
        try:
            return self.rest("GET", f"/repos/{self.repo}/git/ref/heads/{branch}")["object"]["sha"]
        except http.HTTPError as e:
            if e.status == 404:
                return None
            raise

    def compare(self, base, head):
        return self.rest("GET", f"/repos/{self.repo}/compare/{base}...{head}")

    def fast_forward(self, branch, sha):
        return self.rest("PATCH", f"/repos/{self.repo}/git/refs/heads/{branch}", {"sha": sha, "force": False})

    # --- issues ---
    def create_issue(self, title, body, labels=()):
        return self.rest("POST", f"/repos/{self.repo}/issues", {"title": title, "body": body, "labels": list(labels)})

    def get_issue(self, number):
        return self.rest("GET", f"/repos/{self.repo}/issues/{number}")

    def update_issue(self, number, **fields):
        return self.rest("PATCH", f"/repos/{self.repo}/issues/{number}", fields)

    def comment(self, number, body):
        return self.rest("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body})


class Board:
    """A user-owned Projects v2 board with a single-select Status field."""

    def __init__(self, gh, number, owner=config.PROJECT_OWNER):
        self.gh = gh
        data = gh.graphql(
            """query($login:String!,$number:Int!){ user(login:$login){ projectV2(number:$number){
                 id url field(name:"Status"){ ... on ProjectV2SingleSelectField { id options { id name } } } } } }""",
            login=owner,
            number=int(number),
        )
        proj = data["user"]["projectV2"]
        self.id = proj["id"]
        self.url = proj["url"]
        self.status_field = proj["field"]["id"]
        self.options = {o["name"].lower(): o["id"] for o in proj["field"]["options"]}

    def add(self, content_node_id):
        data = self.gh.graphql(
            """mutation($p:ID!,$c:ID!){ addProjectV2ItemById(input:{projectId:$p, contentId:$c}){ item { id } } }""",
            p=self.id,
            c=content_node_id,
        )
        return data["addProjectV2ItemById"]["item"]["id"]

    def set_status(self, item_id, status_name):
        option = self.options.get(status_name.lower())
        if not option:
            raise ValueError(f"No '{status_name}' column on the board (have: {', '.join(self.options)})")
        self.gh.graphql(
            """mutation($p:ID!,$i:ID!,$f:ID!,$o:String!){ updateProjectV2ItemFieldValue(input:{
                 projectId:$p, itemId:$i, fieldId:$f, value:{singleSelectOptionId:$o}}){ projectV2Item { id } } }""",
            p=self.id,
            i=item_id,
            f=self.status_field,
            o=option,
        )

    def add_issue(self, issue, status="Todo"):
        item = self.add(issue["node_id"])
        if status:
            self.set_status(item, status)
        return item
