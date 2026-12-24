"""Offline XRes response shapes, including the actual locked Python-Xlib codec.

The fixture creates bytes only. No Display/socket/native backend/Surface,
screenshot, actual window, process identity, or input permit.
"""
import struct
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from desktop.dsh_visual.x11_client_metadata import XResSelectedQuery,XResConnectionObservation


ROOT=0x50d
OBSERVER_BASE=0x400000
TARGET_BASE=0x600000
TARGET=TARGET_BASE|0x79
MASK=0x1fffff
LOCAL_PID=1234  # synthetic number, NOT an observed PID


def query(**changes):
    fields=dict(version=(1,2),observer_base=OBSERVER_BASE,resource_mask=MASK,root_xid=ROOT,resource_xid=TARGET)
    return XResSelectedQuery(**(fields|changes))


def row(mask,value,base=TARGET_BASE):
    return NS(spec=NS(mask=mask,client=base),value=value)


def reply(*rows):
    return NS(ids=list(rows))


def valid():
    return reply(row(1,[]),row(2,[LOCAL_PID]))


class ExactClientMetadata(unittest.TestCase):
    def test_exact_one_target_request_and_metadata_not_owner_or_surface(self):
        q=query()
        self.assertEqual(q.specs(),[{"client":TARGET,"mask":3}])
        obs=q.decode(valid())
        self.assertEqual(obs,XResConnectionObservation(TARGET,TARGET_BASE,LOCAL_PID))
        self.assertFalse(any(hasattr(obs,name) for name in ('owner','generation','surface','witness','authorized')))
        self.assertEqual(q.decode(reply(row(2,[LOCAL_PID]),row(1,[]))),obs)

    def test_setup_dynamic_resource_mask_not_hardcoded_and_exact_version(self):
        q=XResSelectedQuery.from_replies(NS(server_major=1,server_minor=2),
            NS(resource_id_base=0x100000,resource_id_mask=0x3ffff),
            root_xid=ROOT,resource_xid=0x1c0041)
        self.assertEqual(q.expected_client_base,0x1c0000)
        self.assertEqual(q.decode(reply(row(1,[],base=0x1c0000),row(2,[LOCAL_PID],base=0x1c0000))).client_base,0x1c0000)
        for changes in ({'version':(1,0)},{'version':(1,1)},{'version':(1,3)},
                        {'version':(True,2)},{'version':[1,2]},{'version':(2,0)},
                        {'resource_mask':True},{'resource_mask':0},{'resource_mask':0x1ffffe},
                        {'resource_mask':0x1fffffff},{'observer_base':OBSERVER_BASE+1},
                        {'observer_base':0},{'observer_base':0x40000000}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):query(**changes)

    def test_root_pointerroot_server_xids_and_own_connection_refused(self):
        for target in (0,1,True,None,ROOT,OBSERVER_BASE,OBSERVER_BASE+2,0x20000000,
                       0x40000000|TARGET,0xffffffff,-1,'0x600079',42):
            with self.subTest(target=target),self.assertRaises(ValueError):query(resource_xid=target)
        # A nonzero resource ID base is not a live Window proof, only query metadata.
        self.assertEqual(query(resource_xid=TARGET_BASE).specs(),[{"client":TARGET_BASE,"mask":3}])

    def test_missing_local_pid_no_title_or_NET_WM_PID_fallback(self):
        no_pid=NS(ids=[row(1,[])],_NET_WM_PID=LOCAL_PID,title='fixture')
        for bad in (no_pid,reply(),None,NS(ids=None),NS(ids=tuple(valid().ids)),
                    reply(row(2,[LOCAL_PID])),reply(row(1,[]),row(2,[]))):
            with self.subTest(bad=bad),self.assertRaises(ValueError):query().decode(bad)

    def test_mixed_wrong_client_bits_even_matching_pid_and_swapped_reply_refused(self):
        for base in (TARGET_BASE+1,OBSERVER_BASE,0,0x200000,0x6000,0x40600000,True):
            with self.subTest(base=base):
                for bad in (reply(row(1,[],base),row(2,[LOCAL_PID])),
                            reply(row(1,[],base),row(2,[LOCAL_PID],base))):
                    with self.assertRaises(ValueError):query().decode(bad)

    def test_exact_two_distinct_masks_and_exact_values(self):
        for bad in (reply(row(1,[]),row(1,[])),reply(row(2,[LOCAL_PID]),row(2,[LOCAL_PID])),
                    reply(row(1,[]),row(2,[LOCAL_PID]),row(2,[LOCAL_PID])),
                    reply(row(3,[]),row(2,[LOCAL_PID])),reply(row(1,[]),row(0,[LOCAL_PID])),
                    reply(row(True,[]),row(2,[LOCAL_PID])),reply(row(1,[0]),row(2,[LOCAL_PID])),
                    reply(row(1,()),row(2,[LOCAL_PID])),reply(row(1,[]),row(2,[LOCAL_PID,1])),
                    reply(row(1,[]),row(2,(LOCAL_PID,))),
                    reply(NS(value=[]),row(2,[LOCAL_PID])),reply(row(1,[]),NS(spec=None,value=[LOCAL_PID]))):
            with self.subTest(bad=bad),self.assertRaises(ValueError):query().decode(bad)

    def test_invalid_local_pid_never_resolved_to_os_process(self):
        for pid in (None,True,False,0,-1,2**31,0xffffffff,float(LOCAL_PID),str(LOCAL_PID)):
            with self.subTest(pid=pid),self.assertRaises(ValueError):query().decode(reply(row(1,[]),row(2,[pid])))


try:
    from Xlib import __version__ as locked_version
    from Xlib.ext import res
    from Xlib.protocol import rq
except ImportError:
    locked_version=None


@unittest.skipUnless(locked_version==(0,33),"locked python-xlib 0.33 offline parser unavailable")
class LockedProtocolCodec(unittest.TestCase):
    """Feed fictional X wire bytes only into rq.Struct, without a Display."""

    @staticmethod
    def parsed_reply(records):
        body=b''.join(struct.pack('=III',base,mask,4*len(value))+
                      b''.join(struct.pack('=I',n) for n in value) for base,mask,value in records)
        packet=struct.pack('=BBHII20x',1,0,7,len(body)//4,len(records))+body
        data,rest=res.QueryClientIds._reply.parse_binary(packet,None,rawdict=True)
        if rest:raise AssertionError("unexpected offline fixture remainder")
        return rq.DictWrapper(data)

    def test_real_locked_version_shape_and_one_client_request_encoder(self):
        with patch('socket.socket',side_effect=AssertionError("offline codec only")):
            p=struct.pack('=BBHIHH20x',1,0,7,0,1,2)
            version,rest=res.QueryVersion._reply.parse_binary(p,None,rawdict=True)
            self.assertFalse(rest)
            q=XResSelectedQuery.from_replies(rq.DictWrapper(version),
                NS(resource_id_base=OBSERVER_BASE,resource_id_mask=MASK),
                root_xid=ROOT,resource_xid=TARGET)
            wire=res.QueryClientIds._request.to_binary(opcode=132,specs=q.specs())
            self.assertEqual(wire,struct.pack('=BBHIII',132,4,4,1,TARGET,3))

    def test_real_locked_xres_reply_parser_valid_and_malformed_shapes(self):
        with patch('socket.socket',side_effect=AssertionError("offline codec only")):
            good=[(TARGET_BASE,1,[]),(TARGET_BASE,2,[LOCAL_PID])]
            metadata=query().decode(self.parsed_reply(good))
            self.assertEqual(metadata,XResConnectionObservation(TARGET,TARGET_BASE,LOCAL_PID))
            for entries in (good[:1],[(TARGET_BASE,1,[]),(OBSERVER_BASE,2,[LOCAL_PID])],
                            [(TARGET_BASE,1,[]),(TARGET_BASE,2,[0xffffffff])],
                            [(TARGET_BASE,1,[]),(TARGET_BASE,2,[1,2])],
                            [(TARGET_BASE,1,[0]),(TARGET_BASE,2,[LOCAL_PID])],
                            [(TARGET_BASE,1,[]),(TARGET_BASE,3,[LOCAL_PID])]):
                with self.subTest(entries=entries),self.assertRaises(ValueError):
                    query().decode(self.parsed_reply(entries))
