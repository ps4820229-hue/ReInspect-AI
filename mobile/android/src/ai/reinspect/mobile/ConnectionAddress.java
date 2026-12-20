package ai.reinspect.mobile;
import java.net.URI;
/** Server configuration is an HTTPS origin, never a credential or remote loopback address. */
public final class ConnectionAddress {
 public static String normalize(String value){try{URI u=new URI(value.trim());String h=u.getHost();if(!"https".equalsIgnoreCase(u.getScheme())||h==null||u.getRawUserInfo()!=null||u.getRawQuery()!=null||u.getRawFragment()!=null||!(u.getPath()==null||u.getPath().isEmpty()||u.getPath().equals("/"))||u.getPort()==0||u.getPort()>65535)throw new Exception();String host=h.toLowerCase();if(host.contains(":")||host.matches("[0-9.]+")){java.net.InetAddress numeric=java.net.InetAddress.getByName(host);if(numeric.isLoopbackAddress()||numeric.isAnyLocalAddress())throw new Exception();}if(host.equals("localhost")||host.equals("::1")||host.equals("[::1]")||host.startsWith("127.")||host.equals("0.0.0.0"))throw new Exception();return new URI("https",null,host,u.getPort(),null,null,null).toASCIIString();}catch(Exception e){throw new IllegalArgumentException("Enter the application laptop’s HTTPS address, without a path or credentials. Loopback addresses point to this phone.");}}
 private ConnectionAddress(){}
}
