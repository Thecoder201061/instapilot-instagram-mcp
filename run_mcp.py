"""Absolute-path entry point for MCP clients that cannot set a working directory."""
from pilot.server import app

if __name__=='__main__':
    app.run(transport='stdio')
