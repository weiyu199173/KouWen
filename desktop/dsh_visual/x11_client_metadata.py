"""Dormant X.Org XRes 1.2 metadata contract for one selected X resource.

Uses the *shapes* of the existing python-xlib==0.33 extension and setup
replies. No Display, connection, native event, screen, pixel, input,
permission or owner/generation proof is created here. A trusted future
adapter must separately attest the actual same local X.Org/Xwayland
connection, selected live Window and resource lifetime before observation.
"""

from dataclasses import dataclass


_XID_MASK=(1<<29)-1   # X.Org client resource IDs, excluding server bits.
_CLIENT_XID=1
_LOCAL_CLIENT_PID=2


@dataclass(frozen=True,slots=True,repr=False)
class XResConnectionObservation:
    """Server XRes cached client-connection metadata, NOT a Surface/owner.

    The reported PID is the connection's identification at establishment,
    not proof of the process currently drawing or receiving input. XIDs,
    client bases and PIDs can all be reused. No generation is inferred.
    """
    resource_xid:int
    client_base:int
    connection_pid:int


@dataclass(frozen=True,slots=True,repr=False)
class XResSelectedQuery:
    """Only a query shape for the one explicitly selected non-root XID.

    X.Org uses the same dynamic RESOURCE_ID_MASK in the connection setup
    and in CLIENT_ID(resource). Do not assume a fixed number of client bits
    or query every other client's IDs. Unsupported server shapes fail closed.
    """
    version:tuple[int,int]
    observer_base:int
    resource_mask:int
    root_xid:int
    resource_xid:int

    def __post_init__(self):
        v,b,m,r,w=self.version,self.observer_base,self.resource_mask,self.root_xid,self.resource_xid
        if (type(v) is not tuple or len(v)!=2 or any(type(n) is not int for n in v)
                or v!=(1,2)
                or any(type(n) is not int for n in (b,m,r,w))
                or not 0<m<_XID_MASK or m&(m+1)  # contiguous lower resource bits
                or not 0<b<=_XID_MASK or b&m
                or not 1<r<=0xffffffff or not 1<w<=_XID_MASK or w==r
                or (w&~m) in (0,b)):
            raise ValueError("Unsupported or unbound XRes 1.2 query metadata")

    @classmethod
    def from_replies(cls,version_reply,connection_setup,*,root_xid,resource_xid):
        # Actual locked python-xlib attributes: res_query_version() returns
        # server_major/server_minor; Display.display.info carries the setup.
        # These are supplied from the already independently trusted connection.
        try:
            return cls((version_reply.server_major,version_reply.server_minor),
                       connection_setup.resource_id_base,connection_setup.resource_id_mask,
                       root_xid,resource_xid)
        except AttributeError:
            raise ValueError("Incomplete XRes or connection setup metadata") from None

    @property
    def expected_client_base(self):
        return self.resource_xid&~self.resource_mask

    def specs(self):
        # The native adapter may pass this to its existing connection's
        # res_query_client_ids. Never the wildcard zero or all-mask zero.
        return [{"client":self.resource_xid,"mask":_CLIENT_XID|_LOCAL_CLIENT_PID}]

    def decode(self,reply):
        """Validate exactly the two parsed results for this single query.

        This is NOT a wire decoder or an attestation that a reply came from
        the intended server/request. The already-owned transport must
        provide that provenance. X.Org returns clientAsMask in each entry;
        do not repair malformed/mixed-client/byte-order responses. Other
        extension versions/implementations, missing local PID or duplicate
        or ambiguous records are unsupported, never _NET_WM_PID fallbacks.
        """
        try:
            rows=reply.ids  # python-xlib rq.List of DictWrapper
            if type(rows) is not list or len(rows)!=2:raise ValueError
            seen=set()
            pid=None
            for row in rows:
                base,mask,value=row.spec.client,row.spec.mask,row.value
                if (type(base) is not int or base!=self.expected_client_base
                        or type(mask) is not int or mask not in (_CLIENT_XID,_LOCAL_CLIENT_PID)
                        or mask in seen or type(value) is not list):
                    raise ValueError
                seen.add(mask)
                if mask==_CLIENT_XID:
                    if value:raise ValueError
                else:
                    if len(value)!=1 or type(value[0]) is not int or not 0<value[0]<2**31:
                        raise ValueError
                    pid=value[0]
            if seen!={_CLIENT_XID,_LOCAL_CLIENT_PID} or pid is None:raise ValueError
            return XResConnectionObservation(self.resource_xid,self.expected_client_base,pid)
        except (AttributeError,IndexError,TypeError,ValueError):
            raise ValueError("Incomplete or contradictory XRes client-connection metadata") from None
