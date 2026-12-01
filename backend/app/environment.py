"""Explicit local vs temporary public test configuration; production stays disabled."""
from urllib.parse import urlsplit
from ipaddress import IPv4Address, IPv4Network

LAN_NETWORKS=tuple(IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def lan_address(value):
    try:address=IPv4Address(value)
    except (ValueError,TypeError):return False
    return any(address in network and address not in (network.network_address,network.broadcast_address) for network in LAN_NETWORKS)


def runtime_configuration(environ):
    mode=environ.get('APP_ENV','local')
    origin=environ.get('APP_ORIGIN','http://localhost:5173')
    parsed=urlsplit(origin)
    try:port=parsed.port
    except ValueError:raise RuntimeError('APP_ORIGIN has an invalid port') from None
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
        raise RuntimeError('APP_ORIGIN must be an origin without credentials, path, query or fragment')
    if mode=='local':
        if parsed.scheme not in ('http','https') or parsed.hostname not in ('localhost','127.0.0.1','::1'):
            raise RuntimeError('Local mode requires a loopback origin; use explicit preview mode for public tests')
    elif mode=='lan':
        if environ.get('PREVIEW_TEST_MEDIA_ONLY')!='1':
            raise RuntimeError('LAN preview requires explicit PREVIEW_TEST_MEDIA_ONLY=1')
        if parsed.scheme!='http' or not lan_address(parsed.hostname) or port is None or not 1024<=port<=65535:
            raise RuntimeError('LAN preview requires an RFC1918 IPv4 HTTP origin with an explicit unprivileged port')
    elif mode=='preview':
        if environ.get('PREVIEW_TEST_MEDIA_ONLY')!='1':
            raise RuntimeError('Public preview requires explicit PREVIEW_TEST_MEDIA_ONLY=1')
        if parsed.scheme!='https' or not parsed.hostname or parsed.hostname in ('localhost','127.0.0.1','::1') or port not in (None,443):
            raise RuntimeError('Public preview requires a public HTTPS origin')
    else:
        raise RuntimeError('Formal deployment is disabled until the encrypted cloud video provider is verified')
    return mode,origin.rstrip('/')
