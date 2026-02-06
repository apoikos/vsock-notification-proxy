#!/usr/bin/python3

import sys
import socket
import asyncio

from dbus_next import InvalidAddressError
from dbus_next.service import ServiceInterface, method
from dbus_next.aio import MessageBus


class VsockMessageBus(MessageBus):
    """
    A MessageBus supporting the vsock(7) transport

    bus_address='vsock:cid=2,port=3333'
    """
    def _setup_socket(self):
       for transport, options in self._bus_address:
           if transport == 'vsock':
               self._sock = socket.socket(socket.AF_VSOCK, socket.SOCK_STREAM)
               self._stream = self._sock.makefile('rwb')
               self._fd = self._sock.fileno()
               port = options['port']
               cid = options['cid']
               self._sock.connect((int(cid), int(port)))
               self._sock.setblocking(False)
               break
       else:
            raise InvalidAddressError('Got no valid addresses')


class DesktopNotificationsInterface(ServiceInterface):
    """Implementation of the freedesktop.org desktop notifications standard

    See https://specifications.freedesktop.org/notification-spec/1.3/protocol.html
    """
    def __init__(self, name, host_bus):
        super().__init__(name)
        self._host_bus = host_bus

    async def setup_host_bus(self):
        introspection = await self._host_bus.introspect('org.freedesktop.Notifications',
                                                        '/org/freedesktop/Notifications')
        self._host_proxy = self._host_bus.get_proxy_object('org.freedesktop.Notifications',
                                                          '/org/freedesktop/Notifications',
                                                          introspection)
        self._host_interface = self._host_proxy.get_interface('org.freedesktop.Notifications')

    @method()
    async def GetServerInformation(self) -> 'ssss':
        return await self._host_interface.call_get_server_information()

    @method()
    async def GetCapabilities(self) -> 'as':
        return await self._host_interface.call_get_capabilities()

    @method()
    async def Notify(self,
               app_name: 's',
               replaces_id: 'u',
               app_icon: 's',
               summary: 's',
               body: 's',
               actions: 'as',
               hints: 'a{sv}',
               expire_timeout: 'i') -> 'u':
        return await self._host_interface.call_notify(
                '[work] ' + app_name,
                replaces_id,
                app_icon,
                summary,
                body,
                actions,
                hints,
                expire_timeout)


async def main():
    vm_bus = await MessageBus().connect()
    host_bus_address = f"vsock:cid={socket.VMADDR_CID_HOST},port={sys.argv[1]}"
    host_bus = await VsockMessageBus(bus_address=host_bus_address).connect()

    interface = DesktopNotificationsInterface('org.freedesktop.Notifications', host_bus)
    await interface.setup_host_bus()
    vm_bus.export('/org/freedesktop/Notifications', interface)
    await vm_bus.request_name('org.freedesktop.Notifications')
    await asyncio.get_event_loop().create_future()


def run():
    asyncio.run(main())


if __name__ == "__main__":
    run()
