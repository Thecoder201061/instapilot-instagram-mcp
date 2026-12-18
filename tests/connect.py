"""Start a real stdio MCP subprocess, negotiate features and invoke tools."""
import asyncio
import sys
import os
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(command=sys.executable,args=['-m','pilot.server'],
                                   env=dict(os.environ,PILOT_MODE='demo'))
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            tools = await client.list_tools()
            print('Discovered',len(tools.tools),'tools')
            assert len(tools.tools)==24
            assert len((await client.list_prompts()).prompts)==2
            assert (await client.read_resource('pilot://brand')).contents
            for name,args in [('agent_guide',{}),('account_status',{}),('list_assets',{}),('content_plan',{'start_date':'2027-01-01'}),('calendar',{})]:
                response = await client.call_tool(name,args)
                assert not response.isError,response
                print(name,'passed')
            bad = await client.call_tool('inspect_asset',{'name':'../secret.mp4'})
            assert bad.isError
            print('Invalid path rejected')


asyncio.run(main())
